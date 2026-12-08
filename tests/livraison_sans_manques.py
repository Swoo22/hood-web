"""HOO-253 : répétition de livraison du 8 déc. 2026 (fleuriste V01A, sans téléphone, avis, prix ni Instagram).

Vérifie que l'outil de livraison (/maquette.html?livrer=1) :
1. ne relie jamais un bouton à une partie absente (« Commander » vers #hood-contact sans formulaire) ;
2. ne laisse pas « Maquette préparée par HOOD · aperçu de votre futur site » dans le fichier ;
3. avec « Retirer ce qui manque encore », retire chaque rubrique vide avec son étiquette (« Téléphone »,
   « Aujourd'hui », pastille d'avis vide, titre « Horaires » seul) et garde les liens qui marchent (« Itinéraire ») ;
4. retire la promesse « livrées le jour même » de l'accroche ;
et que le contrôle « Avant la mise en ligne » refuse un lien vers une partie absente et une mention de maquette.
Les mentions légales restent une case « à compléter » (obligatoires) : on la remplit à la main comme l'équipe.

Lancer :  python3 -m http.server 8765 &  puis  python3 tests/livraison_sans_manques.py
"""
import asyncio
import json
import os
import sys

from playwright.async_api import async_playwright

URL = os.environ.get("HOOD_URL", "http://localhost:8765/maquette.html")
CHAMPS = {"_metier": "fleuriste", "m-fleuriste": True, "_modele": "V01A-fleuriste.html", "nom": "Fleurs Essai",
          "ville": "Rouen", "adresse": "12 rue Jeanne d'Arc", "s1": "Bouquets du jour", "s2": "Mariages",
          "s3": "Deuil", "s4": "Plantes vertes"}
CAPTURE = """() => { window.__html = null; if (window.__cap) return; window.__cap = 1;
  const o = HTMLAnchorElement.prototype.click;
  HTMLAnchorElement.prototype.click = function () {
    if (this.download === 'index.html') { fetch(this.href).then(r => r.text()).then(t => { window.__html = t; }); return; }
    return o.call(this); }; }"""
REMPLIR_MENTIONS = """h => { const d = new DOMParser().parseFromString(h, 'text/html');
  d.querySelectorAll('[data-hood-a-completer="mentions légales"]').forEach(x => x.replaceWith('site édité par Fleurs Essai'));
  return '<!DOCTYPE html>\\n' + d.documentElement.outerHTML; }"""


async def telecharger(page):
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
        page = await nav.new_page(viewport={"width": 1280, "height": 900})
        erreurs = []
        page.on("pageerror", lambda e: erreurs.append(str(e)))
        await page.route("**/*supabase.co/**", lambda r: r.abort())
        await page.route("**/challenges.cloudflare.com/**", lambda r: r.abort())
        await page.goto(URL + "?livrer=1", wait_until="domcontentloaded")
        await page.fill("#lv-json", json.dumps({"champs": CHAMPS}))
        await page.click("#lv-ok")
        await page.wait_for_timeout(2500)
        print(await page.text_content("#lv-msg"))

        brut = await telecharger(page)
        liens = await page.evaluate("""h => [...new DOMParser().parseFromString(h, 'text/html').querySelectorAll('a[href^="#"]')]
          .map(a => a.getAttribute('href')).filter(x => x.length > 1)""", brut)
        if "#hood-contact" in liens:
            pb.append("un bouton mène encore à #hood-contact alors que le site n'a pas de formulaire")
        if "Maquette préparée par HOOD" in brut or "aperçu de votre futur site" in brut:
            pb.append("la mention « Maquette préparée par HOOD · aperçu de votre futur site » est restée")
        if "le jour même" in brut:
            pb.append("« livrées le jour même » est resté dans l'accroche")

        await page.check("#lv-sans")
        net = await telecharger(page)
        info = await page.evaluate("""h => { const d = new DOMParser().parseFromString(h, 'text/html');
          const t = e => e ? e.textContent.replace(/\\s+/g, ' ').trim() : '';
          return { strip: t(d.querySelector('.strip')), acces: t(d.querySelector('#acces')),
                   badges: [...d.querySelectorAll('.badge')].filter(b => !b.textContent.trim()).length }; }""", net)
        print(json.dumps(info, ensure_ascii=False))
        for mot in ("Téléphone", "Aujourd'hui"):
            if mot.lower() in info["strip"].lower():
                pb.append(f"étiquette « {mot} » restée sans valeur dans le bandeau")
        if "Itinéraire" not in info["strip"] and "Itinéraire" not in info["acces"]:
            pb.append("le lien « Itinéraire » (qui marche) a été retiré")
        if info["acces"].startswith("Horaires") and "Lundi" not in info["acces"]:
            pb.append("le titre « Horaires » est resté seul")
        if info["badges"]:
            pb.append("pastille vide restée")

        t = await controler(page, net)
        print("[sans les manques, mentions à compléter] " + t.replace("\n", " | ")[:200])
        if not t.startswith("⛔") or "mentions légales" not in t:
            pb.append("les mentions légales à compléter ne bloquent pas la mise en ligne")
        complet = await page.evaluate(REMPLIR_MENTIONS, net)
        t = await controler(page, complet)
        print("[complété] " + t.replace("\n", " | ")[:200])
        if not t.startswith("✅"):
            pb.append("le fichier complété est refusé : " + t[:200])
        t = await controler(page, complet.replace("</body>", '<a class="lien" href="#absente">Réserver</a></body>', 1))
        if not t.startswith("⛔") or "partie absente" not in t:
            pb.append("un lien vers une partie absente n'est pas refusé")
        t = await controler(page, complet.replace("</body>", "<p>Maquette préparée par HOOD pour Fleurs Essai.</p></body>", 1))
        if not t.startswith("⛔") or "maquette" not in t:
            pb.append("une mention de maquette n'est pas refusée")
        if erreurs:
            pb.append("erreur JavaScript : " + erreurs[0])
        await nav.close()
    for x in pb:
        print("ECHEC " + x)
    print("== " + ("OK" if not pb else f"{len(pb)} échec(s)"))
    sys.exit(1 if pb else 0)


asyncio.run(main())
