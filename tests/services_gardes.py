"""Constat du 16 déc. 2026 : les services écrits par le client disparaissaient du site livré quand il n'avait pas donné
leurs prix. Le nettoyage retirait « Votre prix » avec toute la carte du service, puis la partie entière.

Construit chaque modèle comme le pilotage (/maquette?livrer=1&pilotage=1), sans aucun prix, et vérifie que :
1. les services écrits par le client sont tous sur le site ;
2. aucun « Votre prix » ni repère interne ne reste ;
3. un titre de partie réécrit par le client reste (il disparaissait quand il était seul dans son bloc) ;
4. la phrase de « Votre histoire » est sur le site.

Lancer :  python3 tests/services_gardes.py
Variables : CHROME (facultatif) ; HOOD_MODELES (liste de modèles ; défaut : tous).
"""
import asyncio
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
src = open(os.path.join(ICI, "pages_legales.py"), encoding="utf-8").read()
exec(compile(src[:src.index("async def main()")], "pages_legales.py", "exec"))  # servir_local, demander, PARENT, PILOTAGE, choisir, MENTIONS
os.environ.setdefault("HOOD_MODELES", "tous")

# Partis à juste titre : horaires non donnés, offres et engagements du modèle que le client n'a pas confirmés.
NORMAL = re.compile(r"horaires|disponibilit|crédit d'impôt|décennale|certifiée|\d+ minutes", re.I)
TITRES = """() => [...document.body.querySelectorAll('h2')].filter(e => !e.closest('nav,form,footer,button,a,[data-hood],.demo')
  && !e.querySelector('h1,h2,h3,h4,p,li,div,ul,ol,table,section,blockquote,form')).map(e => e.textContent.replace(/\\s+/g, ' ').trim()).filter(x => x.length > 1)"""
SERVICES = {"s1": "Service azur", "s2": "Service brun", "s3": "Service corail", "s4": "Service doré"}


async def main():
    pb, faits = [], 0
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
        metiers = await page.frames[1].evaluate("""async () => { const s = {};
            for (const i of document.querySelectorAll('input[name=metier]')) { i.checked = true; i.dispatchEvent(new Event('change', { bubbles: true }));
              for (const m of window.__hood.modeles()) if (!s[m]) s[m] = i.value; } return s; }""")
        lecteur = await nav.new_page()
        for n, modele in enumerate(choisir()):
            metier = metiers.get(modele)
            if not metier:
                continue
            champs = {"_metier": metier, "m-" + metier: True, "_modele": modele, "nom": "Essai Martin", "ville": "Rouen",
                      "adresse": "12 rue Jeanne d'Arc", "tel": "02 35 12 34 56", "af-num-pro": "10001234567", **SERVICES,
                      "o-apropos": True, "af-eq-seul": True, "af-depuis-plus": True}
            titres = []
            if modele.endswith(".html"):
                with open(os.path.join(ICI, "..", "modeles", modele), encoding="utf-8") as f:
                    await lecteur.set_content(re.sub(r"<script.*?</script>", "", f.read(), flags=re.S), wait_until="domcontentloaded")
                titres = await lecteur.evaluate(TITRES)
                champs["af-retouches"] = json.dumps([{"k": f"section:{i}", "avant": x, "apres": f"Titre client {i}"} for i, x in enumerate(titres)])
            if metier in ("kine", "infirmier", "sagefemme"):  # HOO-259 : honoraires obligatoires sur leur site, le client les donne
                champs.update({"o-tarifs": True, "af-prix-write": True, "af-prix-euro": True, "af-pn-0": "Séance", "af-pp-0": "30"})
            if metier == "autre":
                champs["metierAutre"] = "Atelier de test"
            r = await demander(page, {"hood": "construire", "id": f"s{n}", "champs": champs, "photos": [], "mentions": MENTIONS})
            faits += 1
            if not r.get("ok"):
                pb.append(f"[{modele}] refusé : " + "; ".join(r.get("problemes") or [])[:200])
                continue
            await lecteur.set_content(re.sub(r"<script.*?</script>", "", r["html"], flags=re.S), wait_until="domcontentloaded")
            texte = (await lecteur.evaluate("() => document.body.innerText")).lower()
            manque = [s for s in SERVICES.values() if s.lower() not in texte]
            if manque:
                pb.append(f"[{modele}] services absents du site : " + ", ".join(manque))
            if "je vous accueille depuis plus de dix ans" not in texte:
                pb.append(f"[{modele}] la phrase de « Votre histoire » manque")
            perdus = [x for i, x in enumerate(titres) if f"titre client {i}" not in texte and x.lower() not in texte and not NORMAL.search(x)]
            if perdus:
                pb.append(f"[{modele}] titres réécrits absents du site : " + ", ".join(perdus))
            if "votre prix" in texte or "data-hood-prix-service" in r["html"] or "data-hood-service" in r["html"]:
                pb.append(f"[{modele}] « Votre prix » ou son repère est resté")
        await nav.close()
    if not faits:
        pb.append("aucun modèle construit")
    for x in pb:
        print("ECHEC " + x)
    print(f"== services gardés : {faits} modèles, " + ("OK" if not pb else f"{len(pb)} échec(s)"))
    sys.exit(1 if pb else 0)


asyncio.run(main())
