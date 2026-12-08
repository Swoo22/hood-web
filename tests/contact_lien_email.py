"""HOO-251 : la partie « Nous écrire / Demander un devis » est un lien e-mail, jamais un faux formulaire.

Décision de Steve du 8 déc. 2026 (HOO-236) : tant qu'un vrai formulaire n'est pas prouvé en marche,
les sites livrés affichent un simple lien e-mail vers l'adresse donnée par le client.
Passe par l'outil de livraison (/maquette.html?livrer=1) avec l'option « Formulaire de contact » cochée,
télécharge index.html et vérifie : un lien mailto vers l'adresse fictive, aucun bouton « Envoyer »,
aucun cadre « Votre message ». Sans adresse valide : un repère « à compléter », jamais de faux formulaire.
Aucune donnée n'est envoyée : Supabase et Turnstile sont coupés.

Lancer :  python3 -m http.server 8765 &  puis  python3 tests/contact_lien_email.py
"""
import asyncio
import json
import os
import sys

from playwright.async_api import async_playwright

URL = os.environ.get("HOOD_URL", "http://localhost:8765/maquette.html")
MAIL = "essai@exemple.fr"
BASE = {"nom": "Commerce Essai", "ville": "Lyon", "o-contact": True}
CAS = [
    ("plombier, avec adresse", {**BASE, "m-plombier": True, "_metier": "plombier", "s1": "Débouchage", "af-contact": MAIL}, True),
    ("fleuriste, avec adresse", {**BASE, "m-fleuriste": True, "_metier": "fleuriste", "s1": "Bouquets", "af-contact": MAIL}, True),
    ("plombier, sans adresse (l'e-mail du compte n'est pas dans les réponses)", {**BASE, "m-plombier": True, "_metier": "plombier", "s1": "Débouchage"}, False),
]
FAUX = """d => { const s = d.querySelector('[data-hood="contact"]'); if (!s) return {absent: true};
  const t = s.textContent; const a = s.querySelector('a[href^="mailto:"]');
  return {absent: false, envoyer: /Envoyer/.test(t), message: /Votre message/.test(t),
          mailto: a ? a.getAttribute('href') : '', acompleter: !!s.querySelector('[data-hood-a-completer]')}; }"""


async def un_cas(nav, nom, champs, avec):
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
    print(f"[{nom}] {await page.text_content('#lv-msg')}")
    async with page.expect_download() as dl:
        await page.click("#lv-dl")
    html = open(await (await dl.value).path(), encoding="utf-8").read()
    p2 = await ctx.new_page()
    await p2.route("**/*", lambda r: r.abort() if not r.request.url.startswith("data:") and "about:" not in r.request.url else r.continue_())
    await p2.set_content(html, wait_until="domcontentloaded")
    r = await p2.evaluate("(" + FAUX + ")(document)")
    print(f"[{nom}] {r}")
    if r["absent"]:
        pb.append(f"[{nom}] la partie contact cochée n'est pas sur le site livré")
    else:
        if r["envoyer"] or r["message"]:
            pb.append(f"[{nom}] faux formulaire encore présent (« Envoyer » ou « Votre message »)")
        if avec and r["mailto"] != "mailto:" + MAIL:
            pb.append(f"[{nom}] lien e-mail attendu vers l'adresse fictive, trouvé : {r['mailto']!r}")
        if not avec and (r["mailto"] or not r["acompleter"]):
            pb.append(f"[{nom}] sans adresse : un repère « à compléter » était attendu")
    pb += [f"[{nom}] erreur JavaScript : {e}" for e in erreurs]
    await ctx.close()
    return pb


async def main():
    async with async_playwright() as p:
        nav = await p.chromium.launch(**({"executable_path": os.environ["CHROME"]} if os.environ.get("CHROME") else {}))
        pb = []
        for nom, champs, avec in CAS:
            pb += await un_cas(nav, nom, champs, avec)
        await nav.close()
    if pb:
        print("ÉCHEC\n" + "\n".join(pb))
        sys.exit(1)
    print("OK : lien e-mail à la place du faux formulaire")


asyncio.run(main())
