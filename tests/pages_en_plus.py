"""HOO-273 : un bloc, une page et des photos en plus, sur tous les modèles.

Pour chaque modèle de modeles/, le site est construit comme par le serveur, avec 1 bloc sur l'accueil et 1 page en plus :
- il passe le contrôle « Avant la mise en ligne » ;
- l'onglet est dans le menu du haut et en bas de page, et n'abîme pas le menu (pas de ligne en plus sur ordinateur) ;
- la page en plus a l'en-tête, un seul grand titre, le bloc et le bas de page, sans lien mort ;
- son menu se lit (contraste d'au moins 3 pour 1), et rien ne dépasse sur téléphone.

Lancer :  python3 tests/pages_en_plus.py            (tous les modèles)
          HOOD_MODELES="V01A-fleuriste.html" python3 tests/pages_en_plus.py   CAPTURES=dossier pour des images
"""
import asyncio
import json
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(ICI, "pages_legales.py"), encoding="utf-8").read()
exec(compile(src[:src.index("async def main()")], "pages_legales.py", "exec"))  # servir_local, demander, PARENT, PILOTAGE, choisir, MENTIONS
os.environ.setdefault("HOOD_MODELES", "tous")
BLOCS = [{"id": "b1", "pg": "", "t": "Nos ateliers du samedi", "x": "Deux heures, café compris.", "p": []}, {"id": "b2", "pg": "cours-enfants", "t": "Dès 6 ans", "x": "Un mercredi sur deux.", "p": []}]
PAGE = {"af-blocs": json.dumps(BLOCS), "af-pages": json.dumps([{"s": "cours-enfants", "o": "Cours enfants"}])}
MESURE = """() => { const h = document.querySelector('header') || document.querySelector('nav'), n = document.querySelector('nav'), vis = e => { const r = e.getBoundingClientRect(); return r.width > 1 && r.height > 1 && getComputedStyle(e).visibility !== 'hidden' };
  const lum = c => { const v = c.map(x => { x /= 255; return x <= .03928 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4 }); return .2126 * v[0] + .7152 * v[1] + .0722 * v[2] }, nb = s => (s.match(/[\\d.]+/g) || []).map(Number);
  const onglet = [...document.querySelectorAll('nav a')].find(a => a.textContent.trim() === 'Cours enfants') || null; let contraste = 99;
  const t = onglet && vis(onglet) ? onglet : h && [...h.querySelectorAll('a,b,span')].find(e => vis(e) && e.textContent.trim() && !e.children.length);
  if (t) { let col = nb(getComputedStyle(t).color).slice(0, 3); const r = t.getBoundingClientRect(); let fond = [255, 255, 255];
    for (const e of document.elementsFromPoint(Math.max(1, r.left + r.width / 2), Math.max(1, r.top + r.height / 2))) { const s = getComputedStyle(e), c = nb(s.backgroundColor); if (/url|gradient/.test(s.backgroundImage)) { fond = null; break } if (c.length === 3 || (c[3] || 0) > .5) { fond = c.slice(0, 3); break } }
    if (fond) { const a = lum(col), b = lum(fond); contraste = (Math.max(a, b) + .05) / (Math.min(a, b) + .05) } }
  return { haut: h ? Math.round(h.getBoundingClientRect().height) : 0, nav: n && vis(n) ? Math.round(n.getBoundingClientRect().height) : 0, onglet: !!onglet, visible: !!(onglet && vis(onglet)), droite: onglet ? Math.round(onglet.getBoundingClientRect().right) : 0,
    large: document.documentElement.scrollWidth - innerWidth, h1: document.querySelectorAll('h1').length, contraste: Math.round(contraste * 10) / 10, morts: [...document.querySelectorAll('a')].filter(a => { const x = a.getAttribute('href') || ''; return !x || x === '#' || (/^#./.test(x) && !document.getElementById(x.slice(1))) }).map(a => a.textContent.trim()).slice(0, 3) } }"""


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
        lecteur = await ctx.new_page()
        for n, modele in enumerate(choisir()):
            metier = metiers.get(modele)
            if not metier:
                continue
            base = {"_metier": metier, "m-" + metier: True, "_modele": modele, "nom": "Fleurs Martin", "ville": "Rouen", "adresse": "12 rue Jeanne d'Arc", "tel": "02 35 12 34 56", "af-contact": "contact@fleurs-martin.fr",
                    "s1": "Premier service", "s2": "Deuxième service", "s3": "Troisième service", "s4": "Quatrième service", "af-num-pro": "10001234567", "metierAutre": "Atelier de test" if metier == "autre" else ""}
            if metier in HONORAIRES:
                base.update(TARIF)
            mauvais = []
            avant = await demander(page, {"hood": "construire", "id": f"{n}-a", "champs": base, "photos": [], "mentions": MENTIONS})
            r = await demander(page, {"hood": "construire", "id": f"{n}-b", "champs": {**base, **PAGE}, "photos": [], "mentions": MENTIONS})
            if not r.get("ok") or not avant.get("ok"):
                pb.append(f"[{modele}] refusé : " + "; ".join(r.get("problemes") or avant.get("problemes") or [])[:200])
                continue

            async def mesurer(html, large, nom=None):
                await lecteur.set_viewport_size({"width": large, "height": 900})
                await lecteur.set_content(re.sub(r"<script.*?</script>", "", html, flags=re.S), wait_until="domcontentloaded")
                m = await lecteur.evaluate(MESURE)
                if nom and os.environ.get("CAPTURES"):
                    os.makedirs(os.environ["CAPTURES"], exist_ok=True)
                    await lecteur.screenshot(path=os.path.join(os.environ["CAPTURES"], f"{modele.replace('.html', '')}-{nom}.jpg"), type="jpeg", quality=60)
                return m
            sans, accueil, plus = await mesurer(avant["html"], 1280), await mesurer(r["html"], 1280, "accueil"), await mesurer(r["fichiers"].get("/cours-enfants.html", ""), 1280, "page")
            t0, t1, t2 = await mesurer(avant["html"], 390), await mesurer(r["html"], 390), await mesurer(r["fichiers"].get("/cours-enfants.html", ""), 390, "telephone")
            if "Nos ateliers du samedi" not in r["html"]:
                mauvais.append("bloc absent de l'accueil")
            if r["html"].count('href="cours-enfants.html"') < 2:
                mauvais.append("onglet absent du menu ou du bas de page")
            # Un en-tête sans menu (« registre ») gagne une ligne avec son premier onglet : c'est normal. Avant le cloisonnement (HOO-170),
            # le site témoin gardait l'onglet du site précédent, et cet écart ne se voyait pas.
            if accueil["haut"] > sans["haut"] + (12 if sans["nav"] else 30) or accueil["large"] > max(1, sans["large"]):
                mauvais.append(f"menu abîmé : hauteur {sans['haut']} -> {accueil['haut']}, dépasse de {accueil['large']}")
            if plus["h1"] != 1 or plus["morts"] or "Dès 6 ans" not in r["fichiers"]["/cours-enfants.html"] or "mentions-legales.html" not in r["fichiers"]["/cours-enfants.html"]:
                mauvais.append(f"page : {plus['h1']} grand titre, liens morts {plus['morts']}")
            if plus["contraste"] < 3:
                mauvais.append(f"page : menu illisible, contraste {plus['contraste']}")
            if t1["large"] > max(1, t0["large"]) or t2["large"] > max(1, t0["large"]):
                mauvais.append(f"téléphone : dépasse ({t0['large']} -> {t1['large']}, page {t2['large']})")
            if t2["contraste"] < 3:
                mauvais.append(f"téléphone : en-tête illisible, contraste {t2['contraste']}")
            if mauvais:
                pb.append(f"[{modele}] " + " | ".join(mauvais))
            faits += 1
        await nav.close()
    if not faits:
        pb.append("aucun modèle construit")
    for x in pb:
        print("ECHEC " + x)
    print(f"== pages en plus : {faits} modèles, " + ("OK" if not pb else f"{len(pb)} échec(s)"))
    sys.exit(1 if pb else 0)


if __name__ == "__main__":
    asyncio.run(main())
