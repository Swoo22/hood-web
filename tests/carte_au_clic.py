"""HOO-88 : la carte Google des modèles de l'équipe se charge au clic, jamais avant.

Passe par l'outil de livraison (/maquette.html?livrer=1), qui construit le site exactement
comme le fichier index.html livré au client. Aucune donnée n'est envoyée : Supabase et
Turnstile sont coupés, les réponses collées sont fictives.

Vérifie :
1. avant le clic : aucune requête vers Google Maps, et le bouton « Afficher la carte » est là ;
2. après le clic : un cadre Google Maps (adresse + ville) remplace le bouton et la requête part
   vers www.google.com/maps (sa réponse est montrée si le réseau la laisse passer) ;
3. sans adresse ni ville, le bouton n'apparaît pas.

Lancer :  python3 -m http.server 8765 &  puis  python3 tests/carte_au_clic.py
Variables : HOOD_URL (défaut http://localhost:8765/maquette.html), CHROME (facultatif).
"""
import asyncio
import json
import os
import sys

from playwright.async_api import async_playwright

URL = os.environ.get("HOOD_URL", "http://localhost:8765/maquette.html")


def est_carte(u):
    return "google.com/maps" in u and "/maps/dir/" not in u


async def site(navigateur, champs):
    ctx = await navigateur.new_context(viewport={"width": 1280, "height": 900})
    page = await ctx.new_page()
    erreurs, cartes = [], []
    page.on("pageerror", lambda e: erreurs.append(str(e)))
    page.on("request", lambda r: cartes.append(r.url) if est_carte(r.url) else None)
    await page.route("**/*supabase.co/**", lambda r: r.abort())
    await page.route("**/challenges.cloudflare.com/**", lambda r: r.abort())
    await page.goto(URL + "?livrer=1", wait_until="domcontentloaded")
    await page.fill("#lv-json", json.dumps({"champs": champs}))
    await page.click("#lv-ok")
    await page.wait_for_timeout(1500)
    return ctx, page, page.frame_locator("#frame"), erreurs, cartes


async def main():
    pb = []
    async with async_playwright() as p:
        options = {"args": ["--no-sandbox"]}
        if os.environ.get("CHROME"):
            options["executable_path"] = os.environ["CHROME"]
        nav = await p.chromium.launch(**options)

        base = {"metier": "autre", "m-autre": True, "metierAutre": "Atelier de test", "nom": "Commerce Test"}
        ctx, page, f, erreurs, cartes = await site(nav, {**base, "adresse": "12 rue de la Gare", "ville": "Lyon"})
        btn = f.locator("[data-carte=google]")
        if await btn.count() != 1:
            pb.append(f"{await btn.count()} bouton(s) « Afficher la carte » au lieu de 1")
        else:
            if cartes:
                pb.append("requête vers Google Maps avant le clic : " + cartes[0])
            await btn.click()
            await page.wait_for_timeout(4000)
            cadre = f.locator("iframe[data-carte-chargee]")
            src = await cadre.get_attribute("src") if await cadre.count() == 1 else ""
            if "Lyon" not in (src or "") or "Gare" not in (src or ""):
                pb.append(f"pas de cadre Google Maps avec l'adresse après le clic (src={src!r})")
            if not cartes:
                pb.append("aucune requête vers Google Maps après le clic")
            else:
                rep = None
                for fr in page.frames:
                    if est_carte(fr.url):
                        rep = fr.url
                print("Requête après le clic : " + cartes[0])
                print("Cadre chargé : " + (rep or "non (réseau ?)"))
            if await btn.count():
                pb.append("le bouton reste affiché après le clic")
        if erreurs:
            pb.append("erreur JavaScript : " + erreurs[0])
        await ctx.close()

        ctx, page, f, erreurs, cartes = await site(nav, base)
        n = await f.locator("[data-carte=google]").count()
        if n:
            pb.append("sans adresse ni ville, le bouton « Afficher la carte » est encore là")
        await ctx.close()
        await nav.close()
    for x in pb:
        print("ECHEC " + x)
    print("== " + ("OK" if not pb else f"{len(pb)} échec(s)"))
    sys.exit(1 if pb else 0)


asyncio.run(main())
