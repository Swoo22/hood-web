"""Test automatique du titulaire du nom de domaine (HOO-250, 8 déc. 2026).

L'annuaire public des entreprises est imité dans la page (aucun appel réel) :
  1. réponse 429 (trop de recherches) : le site annonce un nouvel essai, le fait
     une seule fois, puis affiche les résultats ;
  2. entreprise « non diffusible » (nom et adresse « [NON-DIFFUSIBLE] ») : la choisir
     ouvre la saisie à la main avec le SIREN gardé, le nom vide et l'explication ;
  3. un nom sans lettre (un SIREN tapé à la place) ou « [NON-DIFFUSIBLE] » ne rend
     pas le titulaire valide ; un vrai nom tapé, oui.

Lancer :  python3 -m http.server 8765 &  puis  python3 tests/titulaire_annuaire.py
Variables : HOOD_URL (défaut http://localhost:8765/maquette.html), CHROME (facultatif).
"""
import asyncio
import json
import os
import sys

from playwright.async_api import async_playwright

URL = os.environ.get("HOOD_URL", "http://localhost:8765/maquette.html")

SIMULATION = """
() => {
  const C = window.HOOD_COMPTE;
  C.commencer = async (e) => ({ ok: true, mail: false, essai: C.estEssai(e) });
  C.enregistrer = async () => "ok";
  C.lireLocal = async () => null;
}
"""

RESULTATS = {"results": [
    {"siren": "732829320", "nom_complet": "[NON-DIFFUSIBLE]",
     "siege": {"adresse": "[NON-DIFFUSIBLE]"}, "dirigeants": []},
    {"siren": "552100554", "nom_complet": "BOULANGERIE TEST",
     "siege": {"adresse": "1 RUE DU TEST 76000 ROUEN"}, "dirigeants": []},
]}


async def main():
    pb = []
    async with async_playwright() as p:
        options = {"args": ["--no-sandbox"]}
        if os.environ.get("CHROME"):
            options["executable_path"] = os.environ["CHROME"]
        navigateur = await p.chromium.launch(**options)
        page = await navigateur.new_page(viewport={"width": 1280, "height": 900})
        erreurs = []
        page.on("pageerror", lambda e: erreurs.append(str(e)))
        appels = []
        etat429 = {"reste": 0}

        async def annuaire(route):
            appels.append(route.request.url)
            if etat429["reste"] > 0:
                etat429["reste"] -= 1
                await route.fulfill(status=429, body="Too Many Requests.")
            else:
                await route.fulfill(status=200, content_type="application/json",
                                    headers={"access-control-allow-origin": "*"},
                                    body=json.dumps(RESULTATS))

        await page.route("**/recherche-entreprises.api.gouv.fr/**", annuaire)
        await page.route("**/*supabase.co/**", lambda r: r.abort())
        await page.route("**/challenges.cloudflare.com/**", lambda r: r.abort())
        await page.route("**/rdap*/**", lambda r: r.fulfill(status=404, body="{}", headers={"access-control-allow-origin": "*"}))
        await page.goto(URL, wait_until="domcontentloaded")
        await page.evaluate(SIMULATION)

        # Questionnaire jusqu'à l'aperçu, puis « je finalise et je paie »
        secteur = await page.evaluate("document.querySelector('input[name=metier]').closest('.fam').dataset.fam")
        metier = await page.evaluate("document.querySelector('input[name=metier]').value")
        await page.select_option("#secteur", secteur)
        await page.click(f"#m-{metier} + span")
        await page.click("#next")
        await page.fill("#email", "essais+ci-titulaire@hood-web.com")
        await page.fill("#nom", "Commerce Test")
        await page.fill("#ville", "Rouen")
        for _ in range(4):
            await page.click("#next")
            await page.wait_for_timeout(250)
        # Finalisation : on passe les questions jusqu'au choix final
        for _ in range(30):
            if await page.is_visible("#fin-payer"):
                break
            for b in ("#go-pay", "#af-skip", "#af-next", "#next"):
                if await page.is_visible(b):
                    await page.click(b)
                    break
            await page.wait_for_timeout(200)
        await page.click("#fin-payer", timeout=5000)
        await page.wait_for_timeout(600)
        # HOO-269 : l'adresse du site a son écran, puis vient l'entreprise
        await page.click("#af-next")
        await page.wait_for_selector("#tit-q", state="visible", timeout=5000)

        # 1. Réponse 429 puis nouvel essai
        await page.wait_for_timeout(800)
        etat429["reste"] = 1
        del appels[:]
        await page.fill("#tit-q", "732829320")
        await page.wait_for_timeout(1200)
        msg = await page.text_content("#tit-msg")
        if "trop de recherches" not in (msg or ""):
            pb.append(f"429 : message attendu « trop de recherches », obtenu {msg!r}")
        await page.wait_for_timeout(5500)
        if len(appels) != 2:
            pb.append(f"429 : {len(appels)} appel(s) à l'annuaire au lieu de 2")
        boutons = await page.eval_on_selector_all("#tit-res button b", "bs => bs.map(b => b.textContent)")
        if len(boutons) != 2 or "non diffusible" not in boutons[0]:
            pb.append(f"résultats inattendus après le nouvel essai : {boutons!r}")

        # 2. Choisir l'entreprise non diffusible
        await page.click("#tit-res button >> nth=0")
        await page.wait_for_timeout(200)
        etat = await page.evaluate("""() => ({
            nom: document.getElementById('af-tit-nom').value,
            siren: document.getElementById('af-tit-siren').value,
            adresse: document.getElementById('af-tit-adresse').value,
            source: document.getElementById('af-tit-source').value,
            manuel: !document.getElementById('tit-man').hidden,
            aide: !document.getElementById('tit-masque').hidden })""")
        attendu = {"nom": "", "siren": "732829320", "adresse": "", "source": "manuel", "manuel": True, "aide": True}
        if etat != attendu:
            pb.append(f"entreprise non diffusible : {etat!r} au lieu de {attendu!r}")

        # 3. Validation du nom
        await page.fill("#af-tit-adresse", "3 rue de la Paix 76000 Rouen")
        await page.fill("#af-tit-gerant", "Jean Martin")
        await page.fill("#af-tit-tel", "02 35 00 00 00")
        await page.fill("#af-tit-email", "essais+ci-titulaire@hood-web.com")
        for nom, valide in (("892 367 079", False), ("[NON-DIFFUSIBLE]", False), ("Jean Martin", True)):
            await page.fill("#af-tit-nom", nom)
            await page.check("#af-tit-atteste")
            ok = await page.evaluate("""() => { const n = document.getElementById('af-tit-nom').value;
                return /\\p{L}/u.test(n) && !/diffusible/i.test(n); }""")
            await page.click("#af-next")
            await page.wait_for_timeout(200)
            err = (await page.text_content("#err")) or ""
            refuse = "Tapez le nom de l'entreprise" in err
            if valide and refuse:
                pb.append(f"nom {nom!r} refusé à tort : {err!r}")
            if not valide and not refuse:
                pb.append(f"nom {nom!r} accepté à tort (message : {err!r}, contrôle {ok})")

        if erreurs:
            pb.append("erreur JavaScript : " + erreurs[0])
        await navigateur.close()

    for x in pb:
        print("ECHEC " + x)
    print("== titulaire : " + ("OK" if not pb else f"{len(pb)} échec(s)"))
    sys.exit(1 if pb else 0)


asyncio.run(main())
