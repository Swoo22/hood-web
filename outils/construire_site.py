"""HOO-257 (étape 2 de HOO-144) : construire le site d'un client sans personne devant l'écran, puis le contrôler.

Fait, dans un navigateur sans écran, exactement ce que fait l'équipe avec l'outil /maquette.html?livrer=1 :
1. colle les réponses du projet (contenu de la colonne « reponses ») et construit le site ;
2. coche « Retirer ce qui manque encore », puis télécharge index.html ;
3. passe ce fichier au contrôle « Avant la mise en ligne » (HOO-164).
Si le contrôle accepte, le fichier est écrit ; sinon rien n'est écrit et la liste des problèmes est rendue :
le site se livre alors à la main, comme aujourd'hui.

Rien n'est envoyé : Supabase et Turnstile sont coupés, le site est servi depuis ce dossier, en local.
Aujourd'hui, un site construit ainsi est toujours refusé tant que les mentions légales restent « à compléter »
(point à trancher hors de ce script, voir HOO-257).

Lancer :  python3 outils/construire_site.py reponses.json index.html
Sortie (stdout) : une ligne JSON {"ok": bool, "modele": str, "problemes": [str], "fichier": str|null}.
Code de retour : 0 accepté, 2 refusé par le contrôle, 1 réponses illisibles ou construction impossible.
Variables : HOOD_URL (sinon le dossier du dépôt est servi en local), CHROME (facultatif).
"""
import asyncio
import functools
import http.server
import json
import os
import sys
import threading

from playwright.async_api import async_playwright

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def servir():
    """Sert le dossier du dépôt sur un port libre de la machine (127.0.0.1 seulement)."""
    class Silencieux(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    gestion = functools.partial(Silencieux, directory=RACINE)
    serveur = http.server.ThreadingHTTPServer(("127.0.0.1", 0), gestion)
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    return serveur, f"http://127.0.0.1:{serveur.server_address[1]}/maquette.html"


async def construire(reponses, url):
    """Rend (ok, modele, problemes, html). html n'est donné que si le contrôle accepte."""
    async with async_playwright() as p:
        options = {"args": ["--no-sandbox"]}
        if os.environ.get("CHROME"):
            options["executable_path"] = os.environ["CHROME"]
        nav = await p.chromium.launch(**options)
        try:
            ctx = await nav.new_context(viewport={"width": 1280, "height": 900}, accept_downloads=True)
            page = await ctx.new_page()
            erreurs = []
            page.on("pageerror", lambda e: erreurs.append(str(e)))
            await page.route("**/*supabase.co/**", lambda r: r.abort())
            await page.route("**/challenges.cloudflare.com/**", lambda r: r.abort())
            await page.goto(url + "?livrer=1", wait_until="domcontentloaded")
            await page.fill("#lv-json", json.dumps(reponses, ensure_ascii=False))
            await page.click("#lv-ok")
            await page.wait_for_function("() => document.getElementById('lv-msg').textContent.length > 0", timeout=20000)
            await page.wait_for_timeout(1500)
            msg = await page.text_content("#lv-msg")
            if not msg.startswith("Modèle : ") or await page.is_disabled("#lv-dl"):
                return False, "", [msg or "construction impossible"], None
            modele = msg[len("Modèle : "):].split(". Métier")[0]

            await page.check("#lv-sans")
            async with page.expect_download(timeout=30000) as dl:
                await page.click("#lv-dl")
            telecharge = await dl.value
            with open(await telecharge.path(), encoding="utf-8") as f:
                html = f.read()

            await page.evaluate("() => { document.getElementById('lv-ctl').textContent = ''; }")
            await page.set_input_files("#lv-ctl-f", files=[{"name": "index.html", "mimeType": "text/html",
                                                            "buffer": html.encode("utf-8")}])
            await page.wait_for_function("() => document.getElementById('lv-ctl').textContent.length > 0", timeout=20000)
            verdict = await page.text_content("#lv-ctl")
            if erreurs:
                return False, modele, ["erreur JavaScript pendant la construction : " + erreurs[0]], None
            if verdict.startswith("✅"):
                return True, modele, [], html
            problemes = [l.lstrip("• ").strip() for l in verdict.split("\n")[1:] if l.strip()]
            return False, modele, problemes or [verdict.strip()], None
        finally:
            await nav.close()


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return 1
    entree, sortie = argv[1], argv[2]
    try:
        with open(entree, encoding="utf-8") as f:
            reponses = json.load(f)
    except (OSError, ValueError) as e:
        print(json.dumps({"ok": False, "modele": "", "problemes": [f"réponses illisibles : {e}"], "fichier": None},
                         ensure_ascii=False))
        return 1
    serveur = None
    url = os.environ.get("HOOD_URL")
    if not url:
        serveur, url = servir()
    try:
        ok, modele, problemes, html = asyncio.run(construire(reponses, url))
    except Exception as e:  # navigateur absent, page qui ne répond pas… : on le dit, sans rien écrire
        ok, modele, problemes, html = False, "", [f"construction impossible : {str(e).splitlines()[0]}"], None
    finally:
        if serveur:
            serveur.shutdown()
    if ok:
        with open(sortie, "w", encoding="utf-8") as f:
            f.write(html)
    print(json.dumps({"ok": ok, "modele": modele, "problemes": problemes, "fichier": sortie if ok else None},
                     ensure_ascii=False))
    if ok:
        return 0
    return 2 if modele else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
