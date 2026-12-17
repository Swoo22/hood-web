"""Lit le thème d'un modèle existant (couleurs, polices, arrondis, variante d'accueil) tel que le navigateur l'affiche,
pour le reporter sur le socle v2 sans changer l'identité du modèle.
    python3 outils/ds/extraire.py http://localhost:8765 B11-plombier-urgence …   → met à jour outils/ds/themes-auto.json
"""
import asyncio, json, os, sys
from playwright.async_api import async_playwright

ICI = os.path.dirname(os.path.abspath(__file__))
JS = r"""() => {
 const q=s=>document.querySelector(s), cs=(s,p)=>{const e=q(s);return e?getComputedStyle(e)[p]:''};
 const bg=s=>{let e=q(s);while(e){const c=getComputedStyle(e).backgroundColor;if(c&&c!=='rgba(0, 0, 0, 0)'&&c!=='transparent')return c;e=e.parentElement}return getComputedStyle(document.body).backgroundColor};
 const h2=q('.intro h2'),h1=q('.hero h1'),fs=parseFloat(getComputedStyle(h2).fontSize);
 return {
  split: q('.hero').classList.contains('split'),
  bg: bg('body'), ink: cs('body','color'), muted: cs('.intro p','color'), surface: bg('.carte'), line: cs('.dish','borderTopColor'),
  band: bg('.acces'), onband: cs('.acces','color'), onbandmuted: cs('.addr .lbl','color'),
  strip: bg('.strip'), stripink: cs('.strip','color'), stripmuted: cs('.strip .lbl','color'), striplink: cs('.strip .c.full a','color'),
  accent: bg('.acces .btn.acc')||bg('.btn.acc'), onaccent: cs('.acces .btn.acc','color'), accenttext: cs('.intro .lbl','color'),
  heroink: q('.hero').classList.contains('split')?cs('.hero h1','color'):cs('.hero','color'), heroaccent: cs('.hero .lbl','color'), h1em: cs('.hero h1 em','color'),
  foot: bg('footer'), footink: cs('footer','color'), footstrong: cs('footer .logo','color'),
  display: getComputedStyle(h1).fontFamily, hfont: getComputedStyle(h2).fontFamily, body: cs('body','fontFamily'),
  h1w: getComputedStyle(h1).fontWeight, dw: getComputedStyle(h2).fontWeight, h1case: getComputedStyle(h1).textTransform,
  dt: (parseFloat(getComputedStyle(h2).letterSpacing)||0)/fs, r: cs('.btn','borderTopLeftRadius'), ph: bg('.dish .ph')
 }}"""

def rgb(c):
    import re
    n = [float(x) for x in re.findall(r"[\d.]+", c)]
    return n[:3] + [n[3] if len(n) > 3 else 1.0]

def hexa(c):
    r, g, b, a = rgb(c)
    return "#%02X%02X%02X" % (round(r), round(g), round(b)) if a >= .99 else "rgba(%d,%d,%d,%.2f)" % (r, g, b, a)

def lum(c):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4
    r, g, b, _ = rgb(c)
    return .2126 * ch(r) + .7152 * ch(g) + .0722 * ch(b)

def contraste(a, b):
    x, y = sorted([lum(a), lum(b)], reverse=True)
    return (x + .05) / (y + .05)

def lisible(fg, bg, mini=4.5):
    """Assombrit ou éclaircit fg jusqu'à un contraste suffisant sur bg."""
    r, g, b, _ = rgb(fg)
    cible = 0 if lum(bg) > .4 else 255
    for i in range(21):
        t = i / 20
        c = "rgb(%d,%d,%d)" % (r + (cible - r) * t, g + (cible - g) * t, b + (cible - b) * t)
        if contraste(c, bg) >= mini:
            return hexa(c)
    return "#000000" if cible == 0 else "#FFFFFF"

def alpha(c, a):
    r, g, b, _ = rgb(c)
    return "rgba(%d,%d,%d,%.2f)" % (r, g, b, a)

def theme(x):
    repli = {"muted": "ink", "line": "ink", "onbandmuted": "onband", "stripmuted": "stripink", "striplink": "stripink",
             "onaccent": "ink", "accenttext": "accent", "heroaccent": "heroink", "h1em": "heroink", "footstrong": "footink", "ph": "line"}
    for k, v in repli.items():
        if len(rgb(x.get(k) or "")) < 4:
            x[k] = x[v]
    vides = [k for k, v in x.items() if isinstance(v, str) and not v.startswith("rgb") and k not in ("display", "hfont", "body", "h1w", "dw", "h1case", "h2case", "h1m", "h2m", "r") and len(rgb(v or "")) < 4]
    if vides:
        raise SystemExit("couleurs illisibles : " + ", ".join(vides))
    est_clair = lum(x["bg"]) > .4
    j = {
        "--display": x["display"], "--h-font": x["hfont"], "--body": x["body"],
        "--dw": x["dw"], "--h1w": x["h1w"], "--h1-case": x["h1case"], "--h2-case": x["h2case"], "--t-h1-m": x["h1m"], "--t-h2-m": "%dpx" % min(44, round(float(x["h2m"][:-2]))), "--dt": "%.3fem" % max(-.05, min(.05, x["dt"])), "--qw": x["dw"],
        "--r": "%dpx" % min(24, max(2, int(float((x["r"] or "4px").replace("px","")) or 4) * 2)), "--r-btn": x["r"] or "4px",
        "--bg": hexa(x["bg"]), "--surface": hexa(x["surface"]), "--ink": hexa(x["ink"]), "--muted": lisible(x["muted"], x["bg"]),
        "--line": hexa(x["line"]) if rgb(x["line"])[3] > .05 else alpha(x["ink"], .14), "--ph": hexa(x["ph"]),
        "--band": hexa(x["band"]), "--on-band": hexa(x["onband"]), "--on-band-muted": lisible(x["onbandmuted"], x["band"], 3.2), "--band-line": alpha(x["onband"], .16),
        "--strip-bg": hexa(x["strip"]), "--strip-ink": hexa(x["stripink"]), "--strip-muted": lisible(x["stripmuted"], x["strip"], 3.2),
        "--strip-link": lisible(x["striplink"], x["strip"], 3.5), "--strip-line": alpha(x["stripink"], .18),
        "--accent": hexa(x["accent"]), "--on-accent": hexa(x["onaccent"]), "--accent-text": lisible(x["accenttext"], x["bg"]),
        "--hero-ink": hexa(x["heroink"]), "--hero-accent": hexa(x["heroaccent"]), "--h1-em": hexa(x["h1em"]), "--veil": "rgba(10,10,10,.86)",
        "--foot": hexa(x["foot"]), "--foot-ink": lisible(x["footink"], x["foot"], 3.5), "--foot-strong": hexa(x["footstrong"]), "--foot-line": alpha(x["footink"], .2),
        "--bar-bg": alpha(x["bg"], .92),
    }
    return {"variante": "partage" if x["split"] else "photo", "polices": "modele", "jetons": j}

async def main(base, cles):
    f = os.path.join(ICI, "themes-auto.json")
    tout = json.load(open(f)) if os.path.exists(f) else {}
    async with async_playwright() as p:
        b = await p.chromium.launch(args=["--no-sandbox"])
        pg = await b.new_page(viewport={"width": 1440, "height": 900})
        mob = await b.new_page(viewport={"width": 390, "height": 844}, is_mobile=True)
        for c in cles:
            await pg.goto(f"{base}/modeles/{c}.html", wait_until="load")
            x = await pg.evaluate(JS)
            # Tailles des titres sur téléphone : celles du modèle d'origine (le caractère de la v1).
            await mob.goto(f"{base}/modeles/{c}.html", wait_until="load")
            x.update(await mob.evaluate("""() => ({h1m: getComputedStyle(document.querySelector('.hero h1')).fontSize,
                h2m: getComputedStyle(document.querySelector('.intro h2')).fontSize, h2case: getComputedStyle(document.querySelector('.intro h2')).textTransform})"""))
            tout[c] = theme(x)
        await b.close()
    json.dump(tout, open(f, "w"), ensure_ascii=False, indent=1)
    print(len(cles), "thèmes lus")

asyncio.run(main(sys.argv[1], sys.argv[2:]))
