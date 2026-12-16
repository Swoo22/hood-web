"""HOO-235 : le fichier index.html de l'outil de livraison est le site que le client a vu.

Passe par l'outil de livraison (/maquette.html?livrer=1) avec des réponses fictives, télécharge
index.html et le compare à l'aperçu : même texte visible, le service du client présent, aucun prix
en euros inventé. Un modèle d'artisan (plombier) et un modèle de l'équipe (« Autre métier »).
Aucune donnée n'est envoyée : Supabase et Turnstile sont coupés.

Lancer :  python3 -m http.server 8765 &  puis  python3 tests/livraison_comme_apercu.py
Variables : HOOD_URL (défaut http://localhost:8765/maquette.html), CHROME (facultatif).
"""
import asyncio
import json
import os
import re
import sys

from playwright.async_api import async_playwright

URL = os.environ.get("HOOD_URL", "http://localhost:8765/maquette.html")
TEXTE = """d => { const b = d.body.cloneNode(true);
  b.querySelectorAll('script,style,template,noscript').forEach(x => x.remove());
  return b.textContent.replace(/\\s+/g, ' ').trim(); }"""
PRIX = re.compile(r"\d\s?€")
# HOO-253 : écarts voulus entre l'aperçu et le fichier livré. Le fichier ne porte plus les mentions de démonstration
# (bandeau « Maquette préparée par HOOD », « Site de démonstration, non référencé », mentions de maquette)
# et reçoit une partie « Mentions légales » à compléter. On les retire des deux textes avant de comparer.
ECARTS = [re.compile(x) for x in (
    r"Maquette préparée par HOOD pour [^.]*\.\s?",
    r"Maquette préparée par HOOD · (?:aperçu de votre futur site|commerce fictif) · ",
    r"\s?· Site de démonstration, non référencé\.",
    r"Mentions légales : maquette de démonstration[^.]*\.",
    r"Mentions légales : éditeur du site.*?États-Unis\.",
    # HOO-269 : crédits des photos du modèle (licence Unsplash) retirés du fichier livré.
    r"Photos? Unsplash : .*?(?=Site réalisé|$)",
)]


def sans_ecarts(t):
    for r in ECARTS:
        t = r.sub("", t)
    return re.sub(r"\s+", " ", t).strip()

CAS = [
    ("artisan (plombier)", {"m-plombier": True, "_metier": "plombier", "nom": "Plomberie Essai", "ville": "Lyon",
                            "s1": "Débouchage de canalisation"}, "Débouchage de canalisation", False),
    ("équipe (Autre métier)", {"m-autre": True, "_metier": "autre", "metierAutre": "Atelier de test",
                               "nom": "Commerce Essai", "ville": "Lyon", "s1": "Réparation de vélos"},
     "Réparation de vélos", True),
]


async def un_cas(nav, nom, champs, service, equipe):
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
    msg = await page.text_content("#lv-msg")
    print(f"[{nom}] {msg}")
    modele = (re.search(r"Modèle : ([^.]+)\.", msg or "") or [None, ""])[1]
    apercu = await page.frame_locator("#frame").locator("html").evaluate("h => (" + TEXTE + ")(h.ownerDocument)")
    async with page.expect_download() as dl:
        await page.click("#lv-dl")
    chemin = await (await dl.value).path()
    html = open(chemin, encoding="utf-8").read()
    p2 = await ctx.new_page()
    await p2.route("**/*", lambda r: r.abort() if not r.request.url.startswith("data:") and "about:" not in r.request.url else r.continue_())
    await p2.set_content(html, wait_until="domcontentloaded")
    fichier = await p2.evaluate("(" + TEXTE + ")(document)")
    if service not in apercu:
        pb.append(f"[{nom}] le service du client n'est pas dans l'aperçu")
    if service not in fichier:
        pb.append(f"[{nom}] le service du client manque dans le fichier téléchargé")
    if PRIX.search(fichier):
        pb.append(f"[{nom}] prix en euros dans le fichier : {PRIX.search(fichier).group(0)!r}")
    apercu, fichier = sans_ecarts(apercu), sans_ecarts(fichier)
    if apercu != fichier:
        a, b = apercu.split(" "), fichier.split(" ")
        i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
        pb.append(f"[{nom}] texte différent à partir du mot {i} : aperçu « {' '.join(a[i:i+12])} » / fichier « {' '.join(b[i:i+12])} »")
    if "data-hood-edit" in html or "hood-toast" in html:
        pb.append(f"[{nom}] des marques de l'aperçu (retouche, bulle) sont restées dans le fichier")
    if not html.lstrip().lower().startswith("<!doctype html>"):
        pb.append(f"[{nom}] le fichier ne commence pas par <!DOCTYPE html>")
    if erreurs:
        pb.append(f"[{nom}] erreur JavaScript : {erreurs[0]}")
    print(f"[{nom}] modèle {modele or '?'} : aperçu {len(apercu)} car., fichier {len(fichier)} car.")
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
