"""17 déc. 2026, essai d'Aymeric sur plomberie-hood.fr : le menu du téléphone, le numéro lisible, la colonne vide.

1. Site livré : sur téléphone, le ☰ ouvre les mêmes onglets que le menu de l'ordinateur, page en plus comprise, et se referme ; invisible sur ordinateur.
2. Le numéro saisi d'un bloc s'affiche par paires, le lien d'appel ne change pas.
3. Sur ordinateur, une colonne restée seule prend toute la largeur.
4. Aperçu « Téléphone » de l'éditeur : le ☰ s'ouvre aussi.

Lancer :  python3 tests/menu_telephone.py     (TOUS=1 : les 201 modèles, environ 10 minutes)
"""
import asyncio
import glob
import json
import os
import re
import sys

from playwright.async_api import async_playwright

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ICI = os.path.join(RACINE, "tests", "modifier_site.py")
m = {"__file__": ICI, "__name__": "modifier_site"}  # mêmes outils (pages servies, construction comme chez Cloudflare) que modifier_site.py
with open(ICI, encoding="utf-8") as f:
    exec(compile(f.read().replace("sys.exit(asyncio.run(principal()))", ""), ICI, "exec"), m)
PLOMBIER = {"_metier": "plombier", "m-plombier": True, "_modele": "B11-plombier-urgence.html", "nom": "Plomberie Essai", "ville": "Rouen", "adresse": "12 rue Jeanne d'Arc",
            "tel": "0235123456", "s1": "Fuites", "s2": "Changement de WC", "s3": "Douche", "s4": "Urgences", "af-contact": "contact@plomberie-essai.fr", "af-prix-none": True,
            "af-pages": json.dumps([{"s": "nos-chantiers", "o": "Nos chantiers"}]), "af-blocs": json.dumps([{"id": "b1", "pg": "nos-chantiers", "t": "À Rouen", "x": "Une salle de bains refaite.", "p": []}])}
echecs = 0


def ok(cond, nom):
    global echecs
    print(("ok   - " if cond else "ECHEC - ") + nom)
    echecs += not cond


async def ouvrir(nav, html, largeur):
    ctx = await nav.new_context(viewport={"width": largeur, "height": 800}, is_mobile=largeur < 700, has_touch=largeur < 700)
    await ctx.route("**/*", lambda r: r.abort())
    page = await ctx.new_page()
    await page.set_content(html, wait_until="domcontentloaded")
    return ctx, page


async def menu(nav, html, nom):
    """Le menu du téléphone : mêmes onglets que sur ordinateur, lisible, dans l'écran."""
    ctx, page = await ouvrir(nav, html, 390)
    r = await page.evaluate("""() => { const t = l => [...l].filter(a => !/btn/.test(a.className)).map(a => a.textContent.trim() + ' ' + a.getAttribute('href'));
        return { ordi: t(document.querySelectorAll('header nav.desk a')), tel: t(document.querySelectorAll('.hood-menu a')), burger: document.querySelectorAll('.burger').length } }""")
    bon = r["ordi"] == r["tel"] and r["burger"] == (1 if r["tel"] else 0)
    if r["tel"]:
        await page.tap(".hood-menu summary")
        v = await page.evaluate("""() => { const p = document.querySelector('.hood-menu > div'), b = p.getBoundingClientRect(), a = p.querySelector('a'), n = c => c.match(/[\\d.]+/g).slice(0, 3).map(Number),
            L = c => { const [r, g, b] = n(c).map(x => (x /= 255) <= .03928 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4); return .2126 * r + .7152 * g + .0722 * b },
            x = L(getComputedStyle(p).backgroundColor), y = L(getComputedStyle(a).color), q = document.elementFromPoint(b.left + 40, b.top + 24);
            return { dedans: b.width === innerWidth && b.top > 30, contraste: (Math.max(x, y) + .05) / (Math.min(x, y) + .05), devant: !!q && p.contains(q), haut: a.getBoundingClientRect().height } }""")
        bon = bon and v["dedans"] and v["contraste"] >= 4.5 and v["devant"] and v["haut"] >= 44
        r = {**r, **v}
        await page.evaluate("() => document.querySelector('.hood-menu a[href^=\"#\"]')?.click()")
        bon = bon and not await page.evaluate("() => document.querySelector('.hood-menu').open && !!document.querySelector('.hood-menu a[href^=\"#\"]')")
    await ctx.close()
    ok(bon, f"{nom} : menu du téléphone, {len(r['tel'])} onglet(s)" + ("" if bon else f" {r}"))
    return r


async def principal():
    async with async_playwright() as p:
        options = {"args": ["--no-sandbox"]}
        if os.environ.get("CHROME"):
            options["executable_path"] = os.environ["CHROME"]
        nav = await p.chromium.launch(**options)

        s, _ = await m["construire"](nav, PLOMBIER, [])
        ok(s["ok"], f"Plombier : site construit {s.get('problemes') or ''}")
        html = s["html"]
        r = await menu(nav, html, "Plombier, accueil")
        ok("Nos chantiers nos-chantiers.html" in r["tel"], "Plombier : la page en plus a son onglet dans le menu du téléphone")
        await menu(nav, s["fichiers"]["/nos-chantiers.html"], "Plombier, page en plus")
        ok("02 35 12 34 56" in html and ">0235123456" not in html and 'href="tel:0235123456"' in html, "Plombier : numéro par paires, lien d'appel inchangé")
        ctx, page = await ouvrir(nav, html, 1280)
        g = await page.evaluate("""() => { const e = document.querySelector('#moments .grid'); return { menu: getComputedStyle(document.querySelector('.hood-menu')).display,
            moitie: !!e && [...e.children].filter(x => x.offsetHeight).length === 1 && e.children[0].offsetWidth < e.offsetWidth * .9 } }""")
        ok(g["menu"] == "none", "Ordinateur : pas de ☰")
        ok(not g["moitie"], "Ordinateur : « Nos engagements » ne laisse pas une moitié vide")
        await ctx.close()

        site = {"projet": m["PROJET"], "domaine": "plomberie-essai.fr", "modifiable": True, "publications_restantes": 3, "prochaine_le": None,
                "adresse_photos": "https://x.pages.dev/photos/", "champs": PLOMBIER}
        ctx, page, erreurs = await m["ouvrir_client"](nav, site)
        await page.wait_for_selector('[data-aq="modif"]:not([hidden])', timeout=15000)
        await page.click("#d-phone")
        await page.wait_for_timeout(1500)
        f = page.frame(name="frame")
        await f.click(".hood-menu summary")
        ok(await f.is_visible(".hood-menu a") and not erreurs, f"Éditeur, aperçu Téléphone : le ☰ s'ouvre {erreurs[:1]}")
        await ctx.close()

        noms = sorted(os.path.basename(x) for x in glob.glob(os.path.join(RACINE, "modeles", "*.html")))
        for n in noms if os.environ.get("TOUS") else ["V01A-fleuriste.html", "D2-trattoria-photos.html"]:
            metier = re.sub(r"^[A-Z0-9]+-|\.html$", "", n).split("-")[0]
            s, _ = await m["construire"](nav, {**PLOMBIER, "_metier": metier, "_modele": n, "af-pages": "", "af-blocs": ""}, [])
            if not s.get("html"):
                ok(False, f"{n} : pas construit {s.get('problemes')}")
                continue
            await menu(nav, s["html"], n)
        await nav.close()
    print("\nBilan :", "tout est bon" if not echecs else f"{echecs} échec(s)")
    return 1 if echecs else 0


sys.exit(asyncio.run(principal()))
