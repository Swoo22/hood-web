"""HOO-266 : construction en un clic depuis le pilotage (/maquette?livrer=1&pilotage=1).

Vérifie, dans un navigateur sans écran, que le mode pilotage de l'outil de livraison :
1. répond au pilotage (et à lui seul) avec un index.html complet : mentions légales remplies, plus de case
   « à compléter », photos du client rangées dans photos/, contrôle « Avant la mise en ligne » accepté ;
2. refuse sans mentions légales suffisantes, et ne rend alors aucun fichier ;
3. ignore un message venu d'une autre origine que le pilotage.

Les deux sites sont servis depuis ce dossier, sous leurs vraies adresses (https://hood-web.com et
https://hood-pilotage.steve-8ad.workers.dev), sans rien envoyer : Supabase et Turnstile sont coupés.

Lancer :  python3 tests/construire_pilotage.py
"""
import asyncio
import json
import mimetypes
import os
import re
import sys

from playwright.async_api import async_playwright

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PILOTAGE = "https://hood-pilotage.steve-8ad.workers.dev"
PHOTO = "photo-1765880000000-ab12cd.jpg"
LOGO = "logo-1765880000001-cd34ef.png"
# HOO-269 : l'éditeur (titulaire du domaine) sert aux pages « Mentions légales » et « Confidentialité ».
EDITEUR = {"nom": "FLEURS ESSAI SARL", "adresse": "12 rue Jeanne d'Arc, 76000 Rouen", "siren": "732 829 320",
           "gerant": "Jeanne Essai", "email": "gerant@fleurs-essai.fr", "tel": "02 35 12 34 56"}
CHAMPS = {"_metier": "fleuriste", "m-fleuriste": True, "_modele": "V01A-fleuriste.html", "nom": "Fleurs Essai",
          "ville": "Rouen", "adresse": "12 rue Jeanne d'Arc", "tel": "02 35 12 34 56",
          "s1": "Bouquets du jour", "s2": "Mariages", "s3": "Deuil", "s4": "Plantes vertes",
          "af-photos-mine": True, "af-photos-liste": json.dumps([PHOTO]), "af-contact": "contact@fleurs-essai.fr",
          "af-logo-fichier": LOGO}
MENTIONS = ("Site édité par FLEURS ESSAI SARL, siège : 12 rue Jeanne d'Arc, 76000 Rouen, SIREN 732 829 320. "
            "Contact : 02 35 12 34 56. Directeur de la publication : Jeanne Essai. Hébergeur : Cloudflare, Inc., "
            "101 Townsend St, San Francisco, CA 94107, États-Unis.")
TITRE_C10 = "Avec ou sans rendez-vous, du mardi au samedi"
PARENT = """<!doctype html><meta charset=utf-8><body><script>
window.recus=[];addEventListener('message',e=>{if(e.origin==='https://hood-web.com')recus.push(e.data)});
const f=document.createElement('iframe');f.src='https://hood-web.com/maquette.html?livrer=1&pilotage=1';
f.style.cssText='width:1280px;height:900px';document.body.append(f);window.cadre=f;
</script>"""
ETRANGER = """<!doctype html><meta charset=utf-8><body><script>
window.recus=[];addEventListener('message',e=>recus.push(e.data));
const f=document.createElement('iframe');f.src='https://hood-web.com/maquette.html?livrer=1&pilotage=1';
document.body.append(f);window.cadre=f;</script>"""


async def servir_local(route):
    chemin = route.request.url.split("hood-web.com", 1)[1].split("?", 1)[0].split("#", 1)[0] or "/index.html"
    fichier = os.path.normpath(os.path.join(RACINE, chemin.lstrip("/")))
    if not fichier.startswith(RACINE) or not os.path.isfile(fichier):
        if os.path.isfile(fichier + ".html"):
            fichier += ".html"
        else:
            return await route.fulfill(status=404, body="")
    with open(fichier, "rb") as f:
        await route.fulfill(status=200, body=f.read(), content_type=mimetypes.guess_type(fichier)[0] or "application/octet-stream")


async def demander(page, message, attendre=60000):
    await page.evaluate("m => window.cadre.contentWindow.postMessage(m, 'https://hood-web.com')", message)
    await page.wait_for_function("id => window.recus.some(r => r && r.hood === 'construit' && r.id === id)", arg=message["id"], timeout=attendre)
    return await page.evaluate("id => window.recus.find(r => r && r.hood === 'construit' && r.id === id)", message["id"])


async def main():
    pb = []
    async with async_playwright() as p:
        options = {"args": ["--no-sandbox"]}
        if os.environ.get("CHROME"):
            options["executable_path"] = os.environ["CHROME"]
        nav = await p.chromium.launch(**options)
        ctx = await nav.new_context(viewport={"width": 1280, "height": 900})
        erreurs = []
        await ctx.route("**/*supabase.co/**", lambda r: r.abort())
        await ctx.route("**/challenges.cloudflare.com/**", lambda r: r.abort())
        await ctx.route("https://hood-web.com/**", servir_local)
        await ctx.route(PILOTAGE + "/**", lambda r: r.fulfill(status=200, body=PARENT, content_type="text/html"))
        await ctx.route("https://exemple.com/**", lambda r: r.fulfill(status=200, body=ETRANGER, content_type="text/html"))

        page = await ctx.new_page()
        page.on("pageerror", lambda e: erreurs.append(str(e)))
        await page.goto(PILOTAGE + "/essai")
        await page.wait_for_function("() => window.recus.some(r => r && r.hood === 'pret')", timeout=30000)

        r = await demander(page, {"hood": "construire", "id": "a1", "champs": CHAMPS, "photos": [PHOTO, LOGO, "../piege.jpg"], "mentions": MENTIONS, "editeur": EDITEUR})
        if not r.get("ok"):
            pb.append("construction refusée : " + "; ".join(r.get("problemes") or []))
        else:
            html = r["html"]
            if "data-hood-a-completer" in html:
                pb.append("une case « à compléter » reste dans le fichier")
            pages = r.get("fichiers") or {}
            ml, conf = pages.get("/mentions-legales.html", ""), pages.get("/confidentialite.html", "")
            if "Jeanne Essai" not in ml or "732 829 320" not in ml or "Cloudflare" not in ml or "FLEURS ESSAI SARL" not in conf:
                pb.append("pages « Mentions légales » / « Confidentialité » absentes ou incomplètes")
            if 'href="mentions-legales.html"' not in html or 'href="confidentialite.html"' not in html or 'href="#mentions"' in html:
                pb.append("liens du pied de page pas reliés aux pages légales")
            if "Unsplash" in html or "#hood-contact" in html:
                pb.append("crédits photo ou lien « Écrire » sans e-mail restés dans le fichier")
            if 'src="photos/' + LOGO + '"' not in html:
                pb.append("logo du client absent")
            if "photos/" + PHOTO not in html or sorted(r.get("photos") or []) != sorted([PHOTO, LOGO]):
                pb.append("photo du client absente ou mal rangée : " + json.dumps(r.get("photos")))
            if "piege" in html:
                pb.append("un nom de photo non conforme est passé")
            if r.get("modele") != "V01A-fleuriste.html":
                pb.append("modèle inattendu : " + str(r.get("modele")))
            # Lecture sur téléphone (16 déc. 2026) : rien ne déborde à 375 px, la feuille « hood-mobile » est livrée,
            # le dégradé sous le titre de l'accueil (calque vide) n'est pas retiré.
            if 'id="hood-mobile"' not in html or 'class="shade"' not in html and 'class="shade"' in open(os.path.join(RACINE, "modeles", "V01A-fleuriste.html"), encoding="utf-8").read():
                pb.append("feuille mobile absente ou calque décoratif retiré")
            tel = await nav.new_context(viewport={"width": 375, "height": 812}, is_mobile=True)
            await tel.route("**/*", lambda rt: rt.abort() if not rt.request.url.startswith(("data:", "about:")) else rt.continue_())
            vue = await tel.new_page()
            await vue.set_content(html)
            mesure = await vue.evaluate("""() => ({large: document.documentElement.scrollWidth,
                titres: [...document.querySelectorAll('h1,h2')].filter(h => h.scrollWidth > h.clientWidth + 2).map(h => h.textContent.trim().slice(0, 30))})""")
            await tel.close()
            if mesure["large"] > 376 or mesure["titres"]:
                pb.append("débordement sur téléphone : " + json.dumps(mesure, ensure_ascii=False))

        r = await demander(page, {"hood": "construire", "id": "a2", "champs": CHAMPS, "photos": [], "mentions": MENTIONS, "editeur": {**EDITEUR, "siren": ""}})
        if r.get("ok") or r.get("html"):
            pb.append("construit sans mentions légales suffisantes")

        # HOO-170 : deux dossiers à la suite dans la même page. Le second ne garde rien du premier, et un prix égal à
        # celui du modèle (« 22 » chez Salon Margaux), tapé sans « € », n'est pas pris pour un prix recopié.
        salon = {"_metier": "coiffure", "m-coiffure": True, "_modele": "C10-salon-quartier.html", "ville": "Nevers", "adresse": "1 rue du Commerce", "tel": "03 86 12 34 56",
                 "s1": "Coupes", "s2": "Couleur", "s3": "Barbe", "s4": "Chignon", "o-tarifs": True, "af-prix-write": True, "af-prix-euro": True, "af-pn-0": "Coupe homme", "af-pp-0": "22"}
        alice = {**salon, "nom": "Salon Alice", "af-insta": "@salon.alice.essai", "af-pn-1": "Balayage d'Alice", "af-pp-1": "97",
                 "af-retouches": json.dumps([{"k": "section:0", "avant": TITRE_C10, "apres": "Chez Alice on prend son temps"}])}
        for ident, champs in (("b1", alice), ("b2", {**salon, "nom": "Salon Berthe"})):
            r = await demander(page, {"hood": "construire", "id": ident, "champs": champs, "photos": [], "mentions": MENTIONS, "editeur": EDITEUR})
            if not r.get("ok"):
                pb.append(f"[{champs['nom']}] construction refusée : " + "; ".join(r.get("problemes") or []))
                continue
            if r.get("modele") != "C10-salon-quartier.html":
                pb.append(f"[{champs['nom']}] modèle inattendu : {r.get('modele')}")
            if not re.search(r"22\s€", r["html"].replace("&nbsp;", " ")):
                pb.append(f"[{champs['nom']}] le prix du client manque")
            vus = [x for x in ("alice", "97") if re.search(r"(?<![\w.#-])" + x if x == "97" else x, re.sub(r"<style[\s\S]*?</style>", "", r["html"]), re.I)]
            if ident == "b1" and len(vus) < 2:
                pb.append("[Salon Alice] ses propres réponses manquent, l'essai ne prouve rien")
            if ident == "b2" and "alice" in vus:
                pb.append("[Salon Berthe] des réponses du dossier précédent sont sur son site")

        autre = await ctx.new_page()
        await autre.goto("https://exemple.com/")
        await autre.wait_for_timeout(4000)
        await autre.evaluate("m => window.cadre.contentWindow.postMessage(m, '*')",
                             {"hood": "construire", "id": "x", "champs": CHAMPS, "photos": [], "mentions": MENTIONS})
        await autre.wait_for_timeout(5000)
        if await autre.evaluate("() => window.recus.length"):
            pb.append("une autre origine que le pilotage a reçu une réponse")

        if erreurs:
            pb.append("erreurs JavaScript : " + " | ".join(erreurs[:3]))
        await nav.close()
    if pb:
        print("ÉCHEC\n- " + "\n- ".join(pb))
        sys.exit(1)
    print("OK : construction en un clic depuis le pilotage (fichier complet, refus sans mentions, autres origines ignorées)")


asyncio.run(main())
