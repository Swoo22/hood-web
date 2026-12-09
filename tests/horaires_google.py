"""Horaires « Comme sur ma fiche Google » (capture d'Aymeric, 9 déc. 2026, modèle Salon coloriste).

Avant : seul le premier bloc « Horaires » du modèle était rempli ; le tableau du bas gardait ses
jours, avec « comme sur Google » dans chaque case. Pour chaque modèle qui a des horaires, et pour
les choix « Comme sur ma fiche Google » puis « Je les indique », le site construit ne doit plus
contenir « comme sur Google » ni de case « vos horaires » à compléter, et avec la fiche Google
aucun jour ne doit rester affiché sans heures.

Lancer :  python3 -m http.server 8765 &  puis  python3 tests/horaires_google.py
"""
import asyncio
import glob
import json
import os
import re
import sys

from playwright.async_api import async_playwright

URL = os.environ.get("HOOD_URL", "http://localhost:8765/maquette.html")
ICI = os.path.dirname(os.path.abspath(__file__))
MODELES = sorted(os.path.basename(f) for f in glob.glob(os.path.join(ICI, "..", "modeles", "*.html"))
                 if re.search(r">\s*(Nos\s+)?Horaires\s*<", open(f, encoding="utf-8").read(), re.I))
if os.environ.get("HOOD_MODELES"):
    MODELES = [m for m in MODELES if any(x in m for x in os.environ["HOOD_MODELES"].split(","))]
JOURS = re.compile(r"\b(lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)\b", re.I)
HEURE = re.compile(r"\d{1,2}\s*h|\d{1,2}:\d{2}|fermé", re.I)
ECRIT = {"af-horaires-write": True}
for i in range(7):
    ECRIT.update({f"af-h-{i}": i < 5, f"af-h-{i}-a": "09:00", f"af-h-{i}-b": "12:00",
                  f"af-h-{i}-c": "14:00", f"af-h-{i}-d": "18:00"})


async def construire(page, champs):
    await page.goto(URL + "?livrer=1", wait_until="domcontentloaded")
    await page.fill("#lv-json", json.dumps({"champs": champs}))
    await page.click("#lv-ok")
    await page.wait_for_timeout(1800)
    await page.evaluate("""() => { window.__html = null; const o = HTMLAnchorElement.prototype.click;
      HTMLAnchorElement.prototype.click = function () { if (this.download === 'index.html') {
        fetch(this.href).then(r => r.text()).then(t => { window.__html = t; }); return; } return o.call(this); }; }""")
    await page.click("#lv-dl")
    await page.wait_for_function("() => !!window.__html", timeout=20000)
    return await page.evaluate("""h => { const d = new DOMParser().parseFromString(h, 'text/html');
      return { texte: d.body.innerText || d.body.textContent,
               cases: d.querySelectorAll('[data-hood-a-completer="vos horaires"]').length,
               lignes: [...d.querySelectorAll('[data-hood="horaires"] tr, table tr')].map(r => r.textContent.replace(/\\s+/g, ' ').trim()) }; }""",
                                   await page.evaluate("() => window.__html"))


async def main():
    pb = []
    async with async_playwright() as p:
        options = {"args": ["--no-sandbox"]}
        if os.environ.get("CHROME"):
            options["executable_path"] = os.environ["CHROME"]
        nav = await p.chromium.launch(**options)
        page = await nav.new_page(viewport={"width": 1280, "height": 900})
        erreurs = []
        page.on("pageerror", lambda e: erreurs.append(str(e)))
        await page.route("**/*supabase.co/**", lambda r: r.abort())
        await page.route("**/challenges.cloudflare.com/**", lambda r: r.abort())
        await page.goto(URL + "?livrer=1", wait_until="domcontentloaded")
        metier = await page.evaluate("""async () => { const s = await fetch("/maquette.html").then(r => r.text());
          const a = s.indexOf('const CAT=') + 10, cat = JSON.parse(s.slice(a, s.indexOf('];', a) + 1));
          const i = s.indexOf('MDEF='), j = s.indexOf('];', i);
          const mdef = new Function('return ' + s.slice(i + 5, j + 1))();
          const r = {}; cat.forEach(e => { const m = mdef.find(d => d[4](e)); if (m) r[e.f] = m[0]; }); return r; }""")
        for m in MODELES:
            if m not in metier:
                print(f"{m} : aucun métier, ignoré")
                continue
            base = {"_modele": m, "_metier": metier[m], "m-" + metier[m]: True, "nom": "Essai Horaires", "ville": "Paris"}
            for nomchoix, choix in (("fiche Google", {"af-horaires-google": True}), ("indiqués", ECRIT)):
                r = await construire(page, {**base, **choix})
                if "comme sur Google" in r["texte"]:
                    pb.append(f"{m} ({nomchoix}) : « comme sur Google » affiché")
                if r["cases"]:
                    pb.append(f"{m} ({nomchoix}) : {r['cases']} case(s) « vos horaires » à compléter")
                if nomchoix == "fiche Google":
                    seuls = [l for l in r["lignes"] if JOURS.search(l) and not HEURE.search(l)]
                    if seuls:
                        pb.append(f"{m} (fiche Google) : jours sans heures : {seuls[:3]}")
            print(f"{m} vu")
        if erreurs:
            pb.append("erreur JavaScript : " + erreurs[0])
        await nav.close()
    for x in pb:
        print("ECHEC " + x)
    print(f"== {len(MODELES)} modèles, " + ("OK" if not pb else f"{len(pb)} échec(s)"))
    sys.exit(1 if pb else 0)


asyncio.run(main())
