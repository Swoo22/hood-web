"""HOO-269 (retour de Steve, 16 déc. 2026) : sur le site d'un client, « Mentions légales » et « Confidentialité »
ouvrent chacune une vraie page, complète, et le bas de page ne montre ni bloc légal ni crédits photos.

Construit des sites comme le pilotage (/maquette?livrer=1&pilotage=1), puis les ouvre comme un visiteur, sur téléphone,
sans script : clic sur chaque lien, contenu de la page, retour au site.

Lancer :  python3 tests/pages_legales.py
Variables : CHROME (facultatif) ; HOOD_MODELES (liste de modèles, ou « tous » ; défaut : un échantillon) ; CAPTURES.
"""
import asyncio
import json
import os
import re
import sys

from playwright.async_api import async_playwright

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
src = open(os.path.join(ICI, "construire_pilotage.py"), encoding="utf-8").read().replace("\nasyncio.run(main())", "")
exec(compile(src, "construire_pilotage.py", "exec"))  # servir_local, demander, PARENT, PILOTAGE

MENTIONS = ("Site édité par FLEURS MARTIN, SARL au capital de 1 000 €, siège : 12 RUE JEANNE D'ARC 76000 ROUEN, SIREN 732 829 320 "
            "(Registre national des entreprises), TVA FR44 732829320. Contact : jeanne@fleurs-martin.fr, 02 35 12 34 56. "
            "Directeur de la publication : Jeanne Martin. Médiateur de la consommation : CM2C, cm2c.net. "
            "Hébergeur : Cloudflare, Inc., 101 Townsend St, San Francisco, CA 94107, États-Unis, +1 (650) 319-8930.")
ECHANTILLON = ["V01A-fleuriste.html", "B11-plombier-urgence.html", "D2-trattoria-photos.html", "C8-barbier.html", "V53A-osteopathe.html", "V56A-psychologue.html", "V60A-reflexologue.html", "vitrine", "mosaique"]

# HOO-259, lot 2 : ces métiers doivent afficher leurs honoraires ; sans tarifs, le site est refusé (voulu). Les essais les donnent.
HONORAIRES = {"kine", "infirmier", "sagefemme"}
TARIF = {"o-tarifs": True, "af-prix-write": True, "af-pn-0": "Séance", "af-pp-0": "30"}


def choisir():
    v = os.environ.get("HOOD_MODELES")
    if v == "tous":
        return sorted(f for f in os.listdir(os.path.join(RACINE, "modeles")) if f.endswith(".html")) + ["vitrine", "ardoise2", "etiquette", "registre", "mosaique"]
    return v.split(",") if v else ECHANTILLON


async def main():
    pb, cap = [], os.environ.get("CAPTURES")
    async with async_playwright() as p:
        options = {"args": ["--no-sandbox"]}
        if os.environ.get("CHROME"):
            options["executable_path"] = os.environ["CHROME"]
        nav = await p.chromium.launch(**options)
        ctx = await nav.new_context(viewport={"width": 1280, "height": 900})
        await ctx.route("**/*", lambda r: r.abort())
        await ctx.route("https://hood-web.com/**", servir_local)
        await ctx.route(PILOTAGE + "/**", lambda r: r.fulfill(status=200, body=PARENT, content_type="text/html"))
        page = await ctx.new_page()
        await page.goto(PILOTAGE + "/essai")
        await page.wait_for_function("() => window.recus.some(r => r && r.hood === 'pret')", timeout=30000)
        metiers = await page.frames[1].evaluate("""async () => { const t = document.documentElement.innerHTML; const s = {};
            for (const i of document.querySelectorAll('input[name=metier]')) { i.checked = true; i.dispatchEvent(new Event('change', { bubbles: true }));
              for (const m of window.__hood.modeles()) if (!s[m]) s[m] = i.value; } return s; }""")
        visiteur = await nav.new_context(viewport={"width": 390, "height": 844}, java_script_enabled=False)
        site = {}
        await visiteur.route("**/*", lambda r: (r.fulfill(status=200, body=site[r.request.url[19:]], content_type="text/html; charset=utf-8")
                             if r.request.url[19:] in site else r.fulfill(status=404, body="absente")) if r.request.url.startswith("https://client.test/") else r.abort())
        faits = 0
        for n, modele in enumerate(choisir()):
            metier = metiers.get(modele)
            if not metier:
                continue
            champs = {"_metier": metier, "m-" + metier: True, "_modele": modele, "nom": "Fleurs Martin", "ville": "Rouen", "adresse": "12 rue Jeanne d'Arc",
                      "tel": "02 35 12 34 56", "s1": "Premier service", "s2": "Deuxième service", "s3": "Troisième service", "s4": "Quatrième service", "af-num-pro": "10001234567"}
            if metier == "autre":
                champs["metierAutre"] = "Atelier de test"
            if metier in HONORAIRES:
                champs.update(TARIF)
            r = await demander(page, {"hood": "construire", "id": "s%d" % n, "champs": champs, "photos": [], "mentions": MENTIONS})
            if not r.get("ok"):
                pb.append(f"[{modele}] refusé : " + "; ".join(r.get("problemes") or [])[:300])
                continue
            faits += 1
            site.clear()
            site.update({"/": r["html"], **(r.get("fichiers") or {})})
            v = await visiteur.new_page()
            await v.goto("https://client.test/")
            pied = " ".join((await v.locator("footer").first.inner_text()).split())
            if "Unsplash" in pied or "SIREN" in pied or "Maquette" in pied or re.search(r"Photos|Crédit", pied):
                pb.append(f"[{modele}] bas de page chargé : {pied[-200:]}")
            if cap:
                await v.locator("footer").first.scroll_into_view_if_needed()
                await v.screenshot(path=os.path.join(cap, f"pied-{n}.png"))
            for lien, chemin, attendus in (
                    ("Mentions légales", "/mentions-legales.html", ["FLEURS MARTIN, SARL au capital de 1 000 €", "TVA FR44 732829320", "Directeur de la publication Jeanne Martin", "Médiateur de la consommation CM2C", "+1 (650) 319-8930"]),
                    ("Confidentialité", "/confidentialite.html", ["FLEURS MARTIN", "Contact : jeanne@fleurs-martin.fr", "Cloudflare", "cookie", "CNIL"])):
                a = v.locator("footer a", has_text=re.compile("^" + lien + "$"))
                if await a.count() != 1:
                    pb.append(f"[{modele}] {await a.count()} lien(s) « {lien} » dans le bas de page")
                    continue
                await a.click()
                if not v.url.endswith(chemin) or await v.locator("h1").inner_text() != lien:
                    pb.append(f"[{modele}] « {lien} » mène à {v.url}")
                    await v.goto("https://client.test/")
                    continue
                t = " ".join((await v.locator("main").inner_text()).split())
                manque = [x for x in attendus if x not in t]
                if manque or "undefined" in t or "nsplash" in t:
                    pb.append(f"[{modele}] « {lien} » à revoir : {manque or t[:200]}")
                if cap:
                    await v.screenshot(path=os.path.join(cap, f"{chemin[1:5]}-{n}.png"))
                await v.locator("a.retour").click()
                if v.url != "https://client.test/":
                    pb.append(f"[{modele}] « Retour au site » mène à {v.url}")
                    await v.goto("https://client.test/")
            await v.close()
        await nav.close()
    for x in pb:
        print("ECHEC " + x)
    print(f"== pages légales, {faits} site(s) : " + ("OK" if not pb and faits else f"{len(pb)} échec(s)"))
    sys.exit(1 if pb or not faits else 0)


asyncio.run(main())
