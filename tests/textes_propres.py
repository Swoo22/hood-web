"""Retour de Steve (16 déc. 2026) : sur le site livré, jamais « Lundi – samedi : voir nos horaires » quand le client a donné
ses horaires, ni phrase du modèle coupée (« seul interlocuteur,. », « . Un chauffeur », « , même tarif »).

Construit les 206 modèles comme le pilotage (/maquette?livrer=1&pilotage=1), avec puis sans horaires, et relit chaque texte.

Lancer :  python3 tests/textes_propres.py
Variables : CHROME (facultatif) ; HOOD_MODELES (liste de modèles ; défaut : tous).
"""
import asyncio
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
src = open(os.path.join(ICI, "pages_legales.py"), encoding="utf-8").read()
exec(compile(src[:src.index("async def main()")], "pages_legales.py", "exec"))  # servir_local, demander, PARENT, PILOTAGE, choisir, MENTIONS
os.environ.setdefault("HOOD_MODELES", "tous")

ECRIT = {"af-horaires-write": True}
for i in range(7):
    ECRIT.update({f"af-h-{i}": i < 6, f"af-h-{i}-a": "09:00", f"af-h-{i}-b": "12:00", f"af-h-{i}-c": "14:00", f"af-h-{i}-d": "18:00"})
DEUX = {**ECRIT, "af-h-5-c": "", "af-h-5-d": ""}  # samedi matin seulement : deux lignes d'horaires
BANCAL = re.compile(r"voir nos horaires|[.!?]\s+[.,;:](?!\.)|,\s*[,.;]|\s,|^\s*[.,;]\s")
TEXTES = """() => [...document.querySelectorAll('p,ul,li,td,dd,h1,h2,h3,h4,b,span,div')]
  .filter(e => ![...e.children].some(c => /^(P|DIV|UL|LI|TABLE|TBODY|H[1-6]|SECTION)$/.test(c.tagName)))
  .map(e => e.textContent.replace(/\\s+/g, ' ').trim()).filter(Boolean)"""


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
            base = {"_metier": metier, "m-" + metier: True, "_modele": modele, "nom": "Fleurs Martin", "ville": "Rouen", "adresse": "12 rue Jeanne d'Arc",
                    "tel": "02 35 12 34 56", "s1": "Premier service", "s2": "Deuxième service", "s3": "Troisième service", "s4": "Quatrième service", "af-num-pro": "10001234567"}
            if metier in ("kine", "infirmier", "sagefemme"):  # HOO-259 : honoraires obligatoires sur leur site, le client les donne
                base.update({"o-tarifs": True, "af-prix-write": True, "af-prix-euro": True, "af-pn-0": "Séance", "af-pp-0": "30"})
            if metier == "autre":
                base["metierAutre"] = "Atelier de test"
            for cas, choix in (("une ligne", ECRIT), ("deux lignes", DEUX), ("sans horaires", {})):
                r = await demander(page, {"hood": "construire", "id": f"{n}-{cas}", "champs": {**base, **choix}, "photos": [], "mentions": MENTIONS})
                if not r.get("ok"):
                    pb.append(f"[{modele}, {cas}] refusé : " + "; ".join(r.get("problemes") or [])[:200])
                    continue
                await lecteur.set_content(re.sub(r"<script.*?</script>", "", r["html"], flags=re.S), wait_until="domcontentloaded")
                textes = await lecteur.evaluate(TEXTES)
                mauvais = [t for t in dict.fromkeys(textes) if BANCAL.search(t)]
                if mauvais:
                    pb.append(f"[{modele}, {cas}] " + " | ".join(mauvais[:3])[:250])
                if choix and not any("9 h – 12 h" in t for t in textes):
                    pb.append(f"[{modele}, {cas}] les horaires du client n'apparaissent pas")
            faits += 1
        await nav.close()
    if not faits:
        pb.append("aucun modèle construit")
    for x in pb:
        print("ECHEC " + x)
    print(f"== textes propres : {faits} modèles, " + ("OK" if not pb else f"{len(pb)} échec(s)"))
    sys.exit(1 if pb else 0)


asyncio.run(main())
