"""HOO-259 : modèles du soin et du bien-être (relecture de Satoshi, 15 déc. 2026, PR #92).

Pour un modèle par métier (ostéopathe, diététicienne, psychologue, sophrologue, hypnothérapeute,
naturopathe, réflexologie, kinésithérapeute, infirmier, sage-femme), l'outil de livraison (/maquette.html?livrer=1) construit le site, puis on vérifie :
1. le rappel « ne remplace pas un avis (ni un traitement) médical » reste sur le site du client
   et n'est jamais remplacé par « Vos vrais avis clients s'afficheront ici. » ;
2. « Formation : à compléter » et « N° ADELI / RPPS : à compléter » deviennent des cases « à compléter »,
   et le contrôle « Avant la mise en ligne » refuse le site en les citant ;
3. avec « Retirer ce qui manque encore », la pastille « Formation » part, mais le numéro professionnel
   reste une case à compléter (il faut le donner ou l'enlever à la main) ;
4. lot 2 (kinésithérapeute, infirmier, sage-femme) : les honoraires sont obligatoires sur leur site.
   Sans prix donné, ils restent à compléter, même avec « Retirer ce qui manque encore », et le contrôle refuse.

Lancer :  python3 -m http.server 8765 &  puis  python3 tests/rappel_sante.py
"""
import asyncio
import json
import os
import sys

from playwright.async_api import async_playwright

URL = os.environ.get("HOOD_URL", "http://localhost:8765/maquette.html")
# métier, modèle, rappel attendu (None : le modèle n'en a pas), pastilles attendues
CAS = [
    ("osteo", "V53A-osteopathe.html", "ne remplace pas un avis médical", ["votre n° ADELI ou RPPS"]),
    ("dieteticienne", "V54A-dieteticienne.html", None, ["votre n° ADELI ou RPPS"]),
    ("psychologue", "V56B-psychologue.html", None, ["votre n° ADELI ou RPPS"]),
    ("sophrologue", "V57A-sophrologue.html", "ne remplace pas un avis ni un traitement médical", ["votre formation"]),
    ("hypnotherapeute", "V58C-hypnotherapeute.html", "ne remplace pas un avis ni un traitement médical", ["votre formation"]),
    ("naturopathe", "V59B-naturopathe.html", "ne remplace pas un avis ni un traitement médical", ["votre formation"]),
    ("reflexologue", "V60A-reflexologue.html", "ne remplacent pas un avis ni un traitement médical", ["votre formation"]),
    # Lot 2 (Simone, 16 déc. 2026) : honoraires obligatoires sur le site, ils restent à compléter et bloquent la mise en ligne
    ("kine", "V61A-kinesitherapeute.html", None, ["votre n° ADELI ou RPPS", "vos prix"]),
    ("infirmier", "V62B-infirmier.html", None, ["votre n° ADELI ou RPPS", "vos prix"]),
    ("sagefemme", "V63C-sage-femme.html", None, ["votre n° ADELI ou RPPS", "vos prix"]),
]
HONORAIRES = {"kine", "infirmier", "sagefemme"}
CAPTURE = """() => { window.__html = null; if (window.__cap) return; window.__cap = 1;
  const o = HTMLAnchorElement.prototype.click;
  HTMLAnchorElement.prototype.click = function () {
    if (this.download === 'index.html') { fetch(this.href).then(r => r.text()).then(t => { window.__html = t; }); return; }
    return o.call(this); }; }"""
LIRE = """h => { const d = new DOMParser().parseFromString(h, 'text/html');
  d.querySelectorAll('script,style').forEach(x => x.remove());
  return { texte: d.body.textContent.replace(/\\s+/g, ' '),
           cases: [...new Set([...d.querySelectorAll('[data-hood-a-completer]')].map(x => x.getAttribute('data-hood-a-completer')))] }; }"""


async def telecharger(page):
    await page.evaluate("() => { window.__html = null; }")
    await page.evaluate(CAPTURE)
    await page.click("#lv-dl")
    await page.wait_for_function("() => !!window.__html", timeout=20000)
    return await page.evaluate("() => window.__html")


async def controler(page, html):
    await page.evaluate("() => { document.getElementById('lv-ctl').textContent = ''; }")
    await page.set_input_files("#lv-ctl-f", files=[{"name": "index.html", "mimeType": "text/html", "buffer": html.encode()}])
    await page.wait_for_function("() => document.getElementById('lv-ctl').textContent.length > 0", timeout=20000)
    return await page.text_content("#lv-ctl")


async def main():
    pb = []
    async with async_playwright() as p:
        options = {"args": ["--no-sandbox"]}
        if os.environ.get("CHROME"):
            options["executable_path"] = os.environ["CHROME"]
        nav = await p.chromium.launch(**options)
        for metier, modele, rappel, pastilles in CAS:
            page = await nav.new_page(viewport={"width": 1280, "height": 900})
            erreurs = []
            page.on("pageerror", lambda e: erreurs.append(str(e)))
            await page.route("**/*supabase.co/**", lambda r: r.abort())
            await page.route("**/challenges.cloudflare.com/**", lambda r: r.abort())
            await page.route("**/images.unsplash.com/**", lambda r: r.abort())
            await page.goto(URL + "?livrer=1", wait_until="domcontentloaded")
            champs = {"_metier": metier, "m-" + metier: True, "_modele": modele, "nom": "Cabinet Essai",
                      "ville": "Rouen", "adresse": "12 rue Jeanne d'Arc"}
            await page.fill("#lv-json", json.dumps({"champs": champs}))
            await page.click("#lv-ok")
            await page.wait_for_timeout(2500)
            nom = modele.split(".")[0]

            brut = await telecharger(page)
            info = await page.evaluate(LIRE, brut)
            if rappel and rappel not in info["texte"]:
                pb.append(f"{nom} : le rappel « … {rappel} » a disparu du site")
            if rappel and "Vos vrais avis clients" in info["texte"]:
                pb.append(f"{nom} : le rappel médical a été remplacé par « Vos vrais avis clients »")
            for c in pastilles:
                if c not in info["cases"]:
                    pb.append(f"{nom} : « {c} » n'est pas une case à compléter (cases : {info['cases']})")
            t = await controler(page, brut)
            print(f"[{nom}] " + t.replace("\n", " | ")[:220])
            if not t.startswith("⛔") or not all(c in t for c in pastilles):
                pb.append(f"{nom} : le contrôle ne refuse pas le site en citant {pastilles}")

            await page.check("#lv-sans")
            net = await telecharger(page)
            info = await page.evaluate(LIRE, net)
            if "Formation : à compléter" in info["texte"]:
                pb.append(f"{nom} : « Formation : à compléter » est resté après « Retirer ce qui manque encore »")
            if "votre n° ADELI ou RPPS" in pastilles and "votre n° ADELI ou RPPS" not in info["cases"]:
                pb.append(f"{nom} : le numéro professionnel a été retiré au lieu de rester à compléter")
            if rappel and rappel not in info["texte"]:
                pb.append(f"{nom} : le rappel médical a disparu avec « Retirer ce qui manque encore »")
            if metier in HONORAIRES and "vos prix" not in info["cases"]:
                pb.append(f"{nom} : les honoraires manquants ont été retirés au lieu de rester à compléter")
            if metier in HONORAIRES:
                t = await controler(page, net)
                if not t.startswith("⛔") or "vos prix" not in t:
                    pb.append(f"{nom} : sans honoraires, le contrôle ne refuse pas le site ({t[:120]})")
            if erreurs:
                pb.append(f"{nom} : erreur JavaScript : " + erreurs[0])
            await page.close()
        await nav.close()
    for x in pb:
        print("ECHEC " + x)
    print("== " + ("OK" if not pb else f"{len(pb)} échec(s)"))
    sys.exit(1 if pb else 0)


asyncio.run(main())
