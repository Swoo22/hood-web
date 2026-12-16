"""HOO-269 (demande de Steve, 16 déc. 2026) : tout est réglé avant de payer, en 4 écrans courts.

L'annuaire des entreprises, les registres des noms de domaine et le serveur de paiement sont imités (aucun appel réel).
Vérifie :
1. société : statut lu dans l'annuaire (pas redemandé), capital et TVA demandés, texte exact des mentions légales ;
2. impossible d'avancer sans capital, sans réponse sur la TVA, ni de payer sans « mettez-le en ligne » ;
3. une information changée après coup oblige à revalider les mentions ;
4. les réponses envoyées au serveur portent la validation du site et le texte validé ;
5. un refus du serveur ramène à l'écran concerné ;
6. entreprise individuelle : pas de capital, mention « EI » ; métier de santé : le numéro RPPS est demandé.

Les textes attendus sont les mêmes que dans Swoo22/Hood, supabase/functions/tests/pilotage-construction_test.ts.

Lancer :  python3 -m http.server 8765 &  puis  python3 tests/avant_paiement.py
Variables : HOOD_URL, CHROME (facultatifs), CAPTURES (dossier où garder des images des écrans, facultatif).
"""
import asyncio
import json
import os
import sys

from playwright.async_api import async_playwright

URL = os.environ.get("HOOD_URL", "http://localhost:8765/maquette.html")
CAPTURES = os.environ.get("CAPTURES")
HEB = "Hébergeur : Cloudflare, Inc., 101 Townsend St, San Francisco, CA 94107, États-Unis, +1 (650) 319-8930."
SARL = ("Site édité par FLEURS MARTIN, SARL au capital de 1 000 €, siège : 12 RUE JEANNE D'ARC 76000 ROUEN, SIREN 732 829 320 "
        "(Registre national des entreprises), TVA FR44 732829320. Contact : jeanne@fleurs-martin.fr, 02 35 12 34 56. "
        "Directeur de la publication : Jeanne Martin. " + HEB)
EI = ("Site édité par Paul Durand (CABINET DU PORT), entrepreneur individuel (EI), adresse : 3 RUE DE LA PAIX 76000 ROUEN, "
      "SIREN 552 100 554 (Registre national des entreprises). Contact : paul@cabinet-du-port.fr, 06 11 22 33 44. "
      "Directeur de la publication : Paul Durand. Médiateur de la consommation : CM2C, cm2c.net. " + HEB)
SIMULATION = """() => { const C = window.HOOD_COMPTE; window.__payes = []; window.__motif = "stripe";
  C.actif = true; C.commencer = async e => ({ ok: true, mail: false, essai: C.estEssai(e) });
  C.enregistrer = async () => "ok"; C.lireLocal = async () => null;
  C.payer = async (etat, cgv) => { window.__payes.push({ etat: JSON.parse(JSON.stringify(etat)), cgv }); return { motif: window.__motif }; }; }"""
ANNUAIRE = {"fleurs": {"siren": "732829320", "nom_complet": "FLEURS MARTIN", "nature_juridique": "5499",
                       "siege": {"adresse": "12 RUE JEANNE D'ARC 76000 ROUEN"},
                       "dirigeants": [{"type_dirigeant": "personne physique", "prenoms": "JEANNE", "nom": "MARTIN (LEFEVRE)"}]},
            "cabinet": {"siren": "552100554", "nom_complet": "CABINET DU PORT", "nature_juridique": "1000",
                        "siege": {"adresse": "3 RUE DE LA PAIX 76000 ROUEN"},
                        "dirigeants": [{"type_dirigeant": "personne physique", "prenoms": "PAUL", "nom": "DURAND"}]}}
pb = []


def verifier(ok, quoi):
    if not ok:
        pb.append(quoi)


async def ouvrir(nav, metier, nom, tel, taille):
    ctx = await nav.new_context(viewport=taille)
    page = await ctx.new_page()
    page.on("pageerror", lambda e: pb.append("erreur JavaScript : " + str(e)))
    cors = {"access-control-allow-origin": "*"}

    async def annuaire(route):
        x = ANNUAIRE["cabinet" if "abinet" in route.request.url else "fleurs"]
        await route.fulfill(status=200, content_type="application/json", headers=cors, body=json.dumps({"results": [x]}))
    await page.route("**/recherche-entreprises.api.gouv.fr/**", annuaire)
    await page.route("**/*supabase.co/**", lambda r: r.abort())
    await page.route("**/challenges.cloudflare.com/**", lambda r: r.abort())
    await page.route("**/rdap*/**", lambda r: r.fulfill(status=404, body="{}", headers=cors))
    await page.goto(URL, wait_until="domcontentloaded")
    await page.evaluate(SIMULATION)
    secteur = await page.evaluate(f"document.getElementById('m-{metier}').closest('.fam').dataset.fam")
    await page.select_option("#secteur", secteur)
    await page.click(f"#m-{metier} + span")
    await page.click("#next")
    await page.fill("#email", "essais+ci-avant@hood-web.com")
    await page.fill("#nom", nom)
    await page.fill("#ville", "Rouen")
    if tel:
        await page.fill("#tel", tel)
    for _ in range(4):
        await page.click("#next")
        await page.wait_for_timeout(250)
    for _ in range(30):
        if await page.is_visible("#fin-payer"):
            break
        for b in ("#go-pay", "#pay-sticky", "#af-skip", "#af-next", "#next"):
            if await page.is_visible(b):
                await page.click(b)
                break
        await page.wait_for_timeout(200)
    await page.click("#fin-payer")
    return page


async def ecran(page):
    return await page.evaluate("(document.querySelector('.aq:not([hidden])')||{dataset:{}}).dataset.aq")


async def image(page, nom):
    if CAPTURES:
        await page.evaluate("window.scrollTo(0,0)")
        await page.wait_for_timeout(700)
        await page.screenshot(path=os.path.join(CAPTURES, nom + ".png"))


async def suivant(page, attendu, quoi):
    await page.click("#af-next")
    await page.wait_for_timeout(250)
    e = await ecran(page)
    verifier(e == attendu, f"{quoi} : écran {e!r} au lieu de {attendu!r} (message : {await page.text_content('#err')!r})")


async def societe(nav):
    p = await ouvrir(nav, "fleuriste", "Fleurs Martin", "02 35 12 34 56", {"width": 390, "height": 844})
    await p.wait_for_function("document.getElementById('af-dom-dispo').value==='libre'")
    verifier(await ecran(p) == "adresse", "le premier écran n'est pas l'adresse")
    await image(p, "1-adresse")
    await suivant(p, "entreprise", "adresse libre")
    await p.wait_for_selector("#tit-res button")
    await suivant(p, "entreprise", "sans entreprise choisie")
    await p.click("#tit-res button")
    verifier(await p.input_value("#af-tit-gerant") == "Jeanne Martin", "gérante non remplie depuis l'annuaire")
    verifier(await p.input_value("#af-tit-tel") == "02 35 12 34 56", "téléphone du commerce non repris")
    await p.fill("#af-tit-gerant", "Jeanne Martin (née Lefèvre)")
    await p.press("#af-tit-gerant", "Tab")
    verifier(await p.input_value("#af-tit-gerant") == "Jeanne Martin", "parenthèses tapées à la main gardées dans le nom de la gérante")
    await p.fill("#af-tit-email", "jeanne@fleurs-martin.fr")
    await suivant(p, "entreprise", "sans l'accord de l'entreprise")
    await p.check("#af-tit-atteste")
    await image(p, "2-entreprise")
    await suivant(p, "legal", "entreprise complète")
    verifier(not await p.is_visible("#lg-forme"), "le statut est redemandé alors que l'annuaire le donne")
    verifier(not await p.is_visible("#lg-carte"), "les mentions sont montrées avant d'être complètes")
    await image(p, "3-mentions-avant")
    await suivant(p, "legal", "sans capital ni TVA")
    await p.fill("#af-tit-capital", "1000")
    await p.click("input[name=lg-tva][value=oui] + span")
    verifier(await p.input_value("#af-tit-capital") == "1 000", "capital non mis en forme : " + await p.input_value("#af-tit-capital"))
    texte = await p.evaluate("(document.getElementById('lg-texte')||{}).textContent")
    verifier(texte == SARL, f"mentions de la société :\n    obtenu  {texte}\n    attendu {SARL}")
    await image(p, "4-mentions-pretes")
    await suivant(p, "valider", "mentions complètes")
    recap = await p.text_content("#sum")
    verifier("fleurs-martin.fr" in recap and "FLEURS MARTIN" in recap and "290 €" in recap and "10 € / mois" in recap, "récapitulatif incomplet : " + recap)
    verifier("horaires" in (await p.text_content("#a-completer")), "ce qui manque n'est pas annoncé avant le paiement")
    await image(p, "5-on-met-en-ligne")
    # l'aperçu est le site final : rien à compléter, mentions remplies
    await p.wait_for_function("document.getElementById('frame').dataset.fini==='1'")
    # deux dessins qui se croisent ne doivent rien laisser « à compléter » (défaut trouvé le 16 déc.)
    for attente in (0, 30, 120):
        await p.evaluate("document.getElementById('nom').dispatchEvent(new Event('input',{bubbles:true}))")
        await p.evaluate("document.getElementById('af-ton-chaleureux')&&document.querySelector('input[name=opt]').dispatchEvent(new Event('change',{bubbles:true}))")
        await p.wait_for_timeout(attente)
    await p.wait_for_timeout(3500)
    fin = await p.evaluate("""() => { const d = document.getElementById('frame').contentDocument, b = d.body.cloneNode(true);
        b.querySelectorAll('script,style').forEach(x => x.remove());
        return { cases: d.querySelectorAll('[data-hood-a-completer]').length, texte: b.textContent.replace(/\\s+/g, ' ') }; }""")
    verifier(fin["cases"] == 0 and "Vos horaires" not in fin["texte"], f"le site montré avant de payer a encore {fin['cases']} case(s) à compléter")
    serre = lambda x: "".join(x.replace(".", "").split())
    cadre = p.frame_locator("#frame")
    for nom, attendus in (("Mentions légales", SARL.replace("Contact : ", "Contact ").replace("publication : ", "publication ").replace("Hébergeur : ", "Hébergeur ").split(". ")),
                          ("Confidentialité", ["FLEURS MARTIN, SARL", "Contact : jeanne@fleurs-martin.fr", "CNIL"])):
        await cadre.locator("footer a", has_text=nom).first.click()
        await p.wait_for_function("document.getElementById('frame').dataset.fini==='page'")
        try:
            await cadre.locator("h1", has_text=nom).wait_for(timeout=5000)
            t = serre(await cadre.locator("main").inner_text())
            manque = [x for x in attendus if serre(x) not in t]
            verifier(not manque, f"aperçu final : page « {nom} » incomplète : {manque}")
        except Exception:
            verifier(False, f"aperçu final : « {nom} » n'ouvre rien")
        await cadre.locator("a.retour").click()
        await p.wait_for_function("document.getElementById('frame').dataset.fini==='1'")
        await cadre.locator("footer a", has_text="Confidentialité").first.wait_for(timeout=15000)
    verifier("nsplash" not in fin["texte"], "les crédits photos sont encore sur le site")
    # sans la case « mettez-le en ligne », puis sans les CGV
    await p.click("#pay", force=True)
    verifier("mettez-le en ligne" in (await p.text_content("#pay-err")), "on peut payer sans demander la mise en ligne")
    await p.check("#af-ligne-ok")
    await p.click("#pay", force=True)
    verifier("CGV" in (await p.text_content("#pay-err")), "on peut payer sans accepter les CGV")
    verifier(await p.evaluate("window.__payes.length") == 0, "le serveur a été appelé trop tôt")
    await p.check("#cgv-ok")
    verifier(await p.get_attribute("#pay", "aria-disabled") == "false", "bouton Payer encore grisé alors que tout est prêt")
    await p.evaluate("window.__motif='titulaire_nom'")
    await p.click("#pay", force=True)
    await p.wait_for_function("window.__payes.length===1")
    await p.wait_for_timeout(300)
    c = await p.evaluate("window.__payes[0].etat.champs")
    verifier(c.get("af-ligne-ok") is True and c.get("af-legal-texte") == SARL and c.get("af-tit-forme") == "SARL"
             and c.get("af-tit-tva") == "oui" and c.get("af-tit-capital") == "1 000", "réponses envoyées sans la validation : " + json.dumps(c, ensure_ascii=False)[:600])
    verifier(await ecran(p) == "entreprise" and "nom" in (await p.text_content("#err")), "un refus « titulaire_nom » ne ramène pas à l'écran de l'entreprise")
    # une information change : il faut revalider
    await p.fill("#af-tit-gerant", "Jeanne Petit")
    await p.evaluate("document.getElementById('pay').click()")
    await p.wait_for_timeout(200)
    verifier(await ecran(p) == "legal" and await p.evaluate("window.__payes.length") == 1, "payé avec des mentions légales périmées")
    await suivant(p, "valider", "mentions revalidées")
    verifier(not await p.is_checked("#af-ligne-ok"), "la case « mettez-le en ligne » reste cochée après un retour en arrière")
    # revenir en arrière rend l'aperçu modifiable ; « Je complète maintenant » mène à la question des horaires
    await p.wait_for_timeout(800)
    await p.click("#ac-go")
    await p.wait_for_timeout(1500)
    verifier(await ecran(p) == "horaires" and await p.evaluate("document.getElementById('frame').dataset.fini") == "", "« Je complète maintenant » : écran " + str(await ecran(p)))
    await p.context.close()


async def independant(nav):
    p = await ouvrir(nav, "psychologue", "Cabinet du Port", "", {"width": 1280, "height": 900})
    await p.wait_for_function("document.getElementById('af-dom-dispo').value==='libre'")
    await suivant(p, "entreprise", "adresse libre")
    await p.fill("#tit-q", "Cabinet du port")
    await p.wait_for_timeout(900)
    await p.click("#tit-res button")
    await p.fill("#af-tit-tel", "06 11 22 33 44")
    await p.fill("#af-tit-email", "paul@cabinet-du-port.fr")
    await p.check("#af-tit-atteste")
    await suivant(p, "legal", "entreprise complète (EI)")
    verifier(not await p.is_visible("#lg-capital"), "capital demandé à une entreprise individuelle")
    await p.click("input[name=lg-tva][value=non] + span")
    await suivant(p, "legal", "sans numéro RPPS")
    await p.fill("#af-num-pro", "10001234567")
    await p.click("#lg-med-plus")
    await p.fill("#af-tit-mediateur", "CM2C, cm2c.net")
    texte = await p.evaluate("(document.getElementById('lg-texte')||{}).textContent")
    verifier(texte == EI, f"mentions de l'indépendant :\n    obtenu  {texte}\n    attendu {EI}")
    await image(p, "6-ordinateur-mentions")
    await p.wait_for_timeout(1200)
    cadre = await p.evaluate("document.getElementById('frame').contentDocument.body.textContent")
    verifier("RPPS : 10001234567" in cadre, "numéro RPPS absent du site")
    await suivant(p, "valider", "mentions complètes (EI)")
    await image(p, "7-ordinateur-paiement")
    # rechargement de la page : on ne retombe jamais sur le paiement avec un accord perdu
    await p.goto(URL, wait_until="domcontentloaded")
    await p.wait_for_timeout(800)
    verifier(await ecran(p) == "entreprise", "après un rechargement : écran " + str(await ecran(p)))
    await p.context.close()


async def main():
    async with async_playwright() as pw:
        options = {"args": ["--no-sandbox"]}
        if os.environ.get("CHROME"):
            options["executable_path"] = os.environ["CHROME"]
        nav = await pw.chromium.launch(**options)
        await societe(nav)
        await independant(nav)
        await nav.close()
    for x in pb:
        print("ECHEC " + x)
    print("== avant le paiement : " + ("OK" if not pb else f"{len(pb)} échec(s)"))
    sys.exit(1 if pb else 0)


asyncio.run(main())
