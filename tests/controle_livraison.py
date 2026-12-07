"""HOO-164 : le contrôle « Avant la mise en ligne » de l'outil de livraison (/maquette.html?livrer=1).

Construit un site avec des réponses fictives, télécharge index.html, puis le redonne au contrôle :
1) tel quel : il doit être refusé (il reste des cases « à compléter ») ;
2) complété (cases retirées, comme le ferait l'équipe) : il doit être accepté ;
3) complété mais avec un bouton sans destination (lien « # ») : il doit être refusé (HOO-182) ;
4) complété mais avec une note Google écrite à la main et un témoignage recopié du modèle d'exemple : il doit être refusé.
Aucune donnée n'est envoyée : Supabase et Turnstile sont coupés.

Lancer :  python3 -m http.server 8765 &  puis  python3 tests/controle_livraison.py
Variables : HOOD_URL (défaut http://localhost:8765/maquette.html), CHROME (facultatif).
"""
import asyncio
import json
import os
import sys

from playwright.async_api import async_playwright

URL = os.environ.get("HOOD_URL", "http://localhost:8765/maquette.html")

CAS = [
    ("artisan (plombier)", {"m-plombier": True, "_metier": "plombier", "nom": "Plomberie Essai", "ville": "Lyon",
                            "s1": "Débouchage de canalisation"}),
    ("équipe (Autre métier)", {"m-autre": True, "_metier": "autre", "metierAutre": "Atelier de test",
                               "nom": "Commerce Essai", "ville": "Lyon", "s1": "Réparation de vélos"}),
]
AJOUT = '<blockquote>« Intervention rapide et soignée, je recommande vivement cette entreprise. » Marie D.</blockquote><p>4,9 sur Google · 128 avis</p><p>Débouchage : 90 €</p>'


async def controler(page, html):
    await page.set_input_files("#lv-ctl-f", files=[{"name": "index.html", "mimeType": "text/html",
                                                    "buffer": html.encode("utf-8")}])
    await page.wait_for_function("document.getElementById('lv-ctl').textContent.length>0", timeout=15000)
    t = await page.text_content("#lv-ctl")
    await page.evaluate("document.getElementById('lv-ctl').textContent=''")
    return t


async def un_cas(nav, nom, champs):
    pb = []
    ctx = await nav.new_context(viewport={"width": 1280, "height": 900}, accept_downloads=True)
    page = await ctx.new_page()
    erreurs = []
    page.on("pageerror", lambda e: erreurs.append(str(e)))
    await page.route("**/*supabase.co/**", lambda r: r.abort())
    await page.route("**/challenges.cloudflare.com/**", lambda r: r.abort())
    await page.goto(URL + "?livrer=1", wait_until="domcontentloaded")
    await page.fill("#lv-json", json.dumps({"champs": champs}))
    await page.click("#lv-ok")
    await page.wait_for_timeout(2500)
    async with page.expect_download() as dl:
        await page.click("#lv-dl")
    brut = open(await (await dl.value).path(), encoding="utf-8").read()

    t1 = await controler(page, brut)
    print(f"[{nom}] fichier brut : {t1[:200]!r}")
    if not t1.startswith("⛔"):
        pb.append(f"[{nom}] le fichier brut (cases à compléter) n'est pas refusé")

    propre = await page.evaluate("""h => { const d = new DOMParser().parseFromString(h, 'text/html');
      d.querySelectorAll('[data-hood-a-completer]').forEach(x => x.remove());
      d.querySelectorAll('a[data-hood-cta],a[class*=btn],a[class*=button],a[class*=cta]').forEach(x => {
        const h = x.getAttribute('href'); if ((!h || h === '#') && !/\\blogo\\b/.test(x.className)) x.remove(); });
      return '<!DOCTYPE html>\\n' + d.documentElement.outerHTML; }""", brut)
    t2 = await controler(page, propre)
    print(f"[{nom}] fichier complété : {t2[:300]!r}")
    if not t2.startswith("✅"):
        pb.append(f"[{nom}] le fichier complété est refusé : {t2}")

    # HOO-182 : un bouton sans destination (lien « # ») est refusé
    t4 = await controler(page, propre.replace("</body>", '<a class="btn" href="#">Réserver</a></body>', 1))
    print(f"[{nom}] fichier avec un bouton sans destination : {t4[:200]!r}")
    if not t4.startswith("⛔") or "sans destination" not in t4:
        pb.append(f"[{nom}] un bouton sans destination n'est pas refusé")
    # On remet un avis, une note et un prix pris dans le modèle d'exemple réel, s'il en a ; sinon le jeu ci-dessus
    sale = propre.replace("</main>", AJOUT + "</main>", 1) if "</main>" in propre else propre.replace("</body>", AJOUT + "</body>", 1)
    modele = await page.evaluate("""async () => { const m = (document.getElementById('lv-msg').textContent.match(/Modèle : ([^.]+(?:\\.html)?)\\./) || [])[1];
      if (!m || !m.endsWith('.html')) return ''; return await (await fetch('modeles/' + encodeURIComponent(m))).text(); }""")
    if modele:
        extrait = await page.evaluate("""h => { const d = new DOMParser().parseFromString(h, 'text/html');
          const b = d.querySelector('blockquote'); return b ? b.outerHTML : ''; }""", modele)
        if extrait:
            sale = sale.replace("</body>", extrait + "</body>", 1)
    t3 = await controler(page, sale)
    if "4,9 sur Google" not in t3 or "90 €" in propre:
        pb.append(f"[{nom}] la note Google écrite à la main n'est pas refusée")
    print(f"[{nom}] fichier avec contenu du modèle : {t3[:300]!r}")
    if not t3.startswith("⛔"):
        pb.append(f"[{nom}] un avis ou un prix du modèle d'exemple n'est pas refusé")
    if erreurs:
        pb.append(f"[{nom}] erreur JavaScript : {erreurs[0]}")
    await ctx.close()
    return pb


async def main():
    pb = []
    async with async_playwright() as p:
        options = {"args": ["--no-sandbox"]}
        if os.environ.get("CHROME"):
            options["executable_path"] = os.environ["CHROME"]
        nav = await p.chromium.launch(**options)
        for c in CAS:
            pb += await un_cas(nav, *c)
        await nav.close()
    for x in pb:
        print("ECHEC " + x)
    print("== " + ("OK" if not pb else f"{len(pb)} échec(s)"))
    sys.exit(1 if pb else 0)


asyncio.run(main())
