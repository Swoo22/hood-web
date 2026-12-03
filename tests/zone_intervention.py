"""HOO-232 : la zone d'intervention de l'exemple est remplacée sans toucher au texte du client.

Passe par l'outil de livraison (/maquette.html?livrer=1), qui construit le site exactement
comme le fichier index.html livré au client. Aucune donnée n'est envoyée : Supabase et
Turnstile sont coupés, les réponses collées sont fictives.

Pour les 10 modèles plombier, électricien et chauffagiste (B11 à H20), avec un client dont
les communes et le nom contiennent une commune de l'exemple :
1. la zone du client apparaît une seule fois dans le bloc « Zone d'intervention » ;
2. le nom du commerce reste intact ;
3. la zone de l'exemple, et son rayon (« et 30 km »), ne restent pas dans la page (HOO-153).
Les deux cas du ticket (B11 à Nantes, B12 à Lyon) sont écrits tels quels.

Lancer :  python3 -m http.server 8765 &  puis  python3 tests/zone_intervention.py
Variables : HOOD_URL (défaut http://localhost:8765/maquette.html), CHROME (facultatif).
"""
import asyncio
import json
import os
import re
import sys

from playwright.async_api import async_playwright

URL = os.environ.get("HOOD_URL", "http://localhost:8765/maquette.html")

# (modèle, métier, ville, communes, nom) ; None : déduit de la zone de l'exemple du modèle.
CAS = [
    ("B11-plombier-urgence.html", "plombier", "Nantes", "Rezé, Saint-Herblain", "Plomberie de Saint-Herblain"),
    ("B12-plombier-salle-de-bain.html", "plombier", "Lyon", "Villeurbanne, Bron", "Plomberie Test"),
    ("B13-plombier-artisan.html", "plombier", None, None, None),
    ("B14-plombier-sos.html", "plombier", None, None, None),
    ("E15-electricien-urgence.html", "electricien", None, None, None),
    ("E16-electricien-renovation.html", "electricien", None, None, None),
    ("E17-electricien-artisan.html", "electricien", None, None, None),
    ("H18-chauffagiste-pac.html", "chauffagiste", None, None, None),
    ("H19-chauffagiste-confort.html", "chauffagiste", None, None, None),
    ("H20-chauffagiste-entretien.html", "chauffagiste", None, None, None),
]

LIRE_BLOC = """(b) => {
  const lab = [...b.querySelectorAll('div,span,p,h2,h3,h4,dt,strong,b')]
    .find(x => /^\\s*zone d['’]intervention\\s*$/i.test(x.textContent) && !x.closest('[data-hood]'));
  const v = lab && lab.nextElementSibling;
  return v ? { zone: v.textContent.replace(/\\s+/g, ' ').trim(),
               parts: [...v.childNodes].map(c => c.textContent.replace(/\\s+/g, ' ').trim()) } : null;
}"""

LIRE_EXEMPLE = "async (f) => { const d = new DOMParser().parseFromString(await (await fetch('modeles/' + f)).text(), 'text/html'); return (" + LIRE_BLOC + ")(d.body); }"


async def ouvrir(navigateur, champs):
    ctx = await navigateur.new_context(viewport={"width": 1280, "height": 900})
    page = await ctx.new_page()
    erreurs = []
    page.on("pageerror", lambda e: erreurs.append(str(e)))
    await page.route("**/*supabase.co/**", lambda r: r.abort())
    await page.route("**/challenges.cloudflare.com/**", lambda r: r.abort())
    await page.goto(URL + "?livrer=1", wait_until="domcontentloaded")
    if champs:
        await page.fill("#lv-json", json.dumps({"champs": champs}))
        await page.click("#lv-ok")
        await page.wait_for_timeout(1200)
    return ctx, page, erreurs


async def main():
    pb = []
    async with async_playwright() as p:
        options = {"args": ["--no-sandbox"]}
        if os.environ.get("CHROME"):
            options["executable_path"] = os.environ["CHROME"]
        nav = await p.chromium.launch(**options)
        for modele, metier, ville, communes, nom in CAS:
            ctx, page, _ = await ouvrir(nav, None)
            ex = await page.evaluate(LIRE_EXEMPLE, modele)
            await ctx.close()
            if not ex:
                pb.append(f"{modele} : pas de bloc « Zone d'intervention » dans le modèle")
                continue
            mots = [m.strip() for t in ex["parts"] for m in re.split(r"(?:^|\s)et\s|[,·]", t)
                    if len(m.strip()) > 3 and not re.match(r"\d|métropole|alentours", m.strip(), re.I)]
            if communes is None:
                ville = "Testville"
                communes = ", ".join(mots[1:2] + ["Montagny"])
                nom = "Atelier de " + (mots[-1] if mots else "Testville")
            champs = {"metier": metier, "m-" + metier: True, "_modele": modele, "nom": nom, "ville": ville,
                      "af-zone-15": True, "af-communes": communes}
            ctx, page, erreurs = await ouvrir(nav, champs)
            corps_loc = page.frame_locator("#frame").locator("body")
            corps = await corps_loc.inner_text()
            bloc = await corps_loc.evaluate(LIRE_BLOC)
            attendu = "Jusqu'à 15 km : " + ", ".join(c.strip() for c in communes.split(","))
            if bloc is None:
                pb.append(f"{modele} : bloc « Zone d'intervention » introuvable sur le site")
            elif bloc["zone"] != attendu:
                pb.append(f"{modele} : bloc zone = {bloc['zone']!r}, attendu {attendu!r}")
            if "Jusqu'à 15 km : Jusqu'à 15 km" in corps:
                pb.append(f"{modele} : zone du client répétée")
            if nom not in corps:
                pb.append(f"{modele} : le nom « {nom} » n'est plus intact dans la page")
            if ex["zone"] in corps:
                pb.append(f"{modele} : la zone de l'exemple « {ex['zone']} » reste dans la page")
            # HOO-153 (non-régression) : le rayon de l'exemple (« et 30 km », « 20 km autour ») ne reste nulle part
            for t in ex["parts"]:
                if re.search(r"\d+\s*km", t) and t.strip() in corps:
                    pb.append(f"{modele} : le rayon de l'exemple « {t.strip()} » reste dans la page")
            if erreurs:
                pb.append(f"{modele} : erreur JavaScript : {erreurs[0]}")
            print(f"{modele} : exemple={ex['zone']!r} nom={nom!r} bloc={bloc and bloc['zone']!r}")
            await ctx.close()
        await nav.close()
    for x in pb:
        print("ECHEC " + x)
    print("== " + ("OK" if not pb else f"{len(pb)} échec(s)"))
    sys.exit(1 if pb else 0)


asyncio.run(main())
