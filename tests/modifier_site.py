"""HOO-273 : modifier un site en ligne. Sans rien envoyer : Supabase et la fonction serveur sont imités.

1. Construction par le serveur (/maquette?livrer=1&serveur=1) : la page rend le site en base64, avec les retouches, les photos
   ajoutées à la galerie, un bloc sur l'accueil et une page en plus avec son onglet ; une balise dans un texte reste du texte.
2. Éditeur du client (/maquette?modifier=1) : ni domaine, ni mentions légales ; rien ne part avant « Publier » ; seuls les
   changements partent ; chaque réponse du serveur a son message ; essayé sur téléphone.
3. Retour à l'espace si le site n'est pas modifiable.
4. Équipe (/maquette?modifier=1&equipe=1, dans le pilotage) : un bloc et une page demandés sont déjà posés ; une autre origine est ignorée.

Lancer :  python3 tests/modifier_site.py   (CAPTURES=dossier pour garder des images)
"""
import asyncio
import base64
import json
import mimetypes
import os
import re
import sys

from playwright.async_api import async_playwright

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PILOTAGE = "https://pilotage.hood-web.com"
CAPTURES = os.environ.get("CAPTURES")
PROJET = "11111111-1111-4111-8111-111111111111"
P1, P2, P3, P4 = (f"photo-176588000000{i}-ab12c{i}.jpg" for i in range(1, 5))
EDITEUR = {"nom": "FLEURS ESSAI SARL", "adresse": "12 rue Jeanne d'Arc, 76000 Rouen", "siren": "732 829 320", "gerant": "Jeanne Essai",
           "email": "gerant@fleurs-essai.fr", "tel": "02 35 12 34 56"}
MENTIONS = ("Site édité par FLEURS ESSAI SARL, siège : 12 rue Jeanne d'Arc, 76000 Rouen, SIREN 732 829 320. Contact : 02 35 12 34 56. "
            "Directeur de la publication : Jeanne Essai. Hébergeur : Cloudflare, Inc., 101 Townsend St, San Francisco, CA 94107, États-Unis.")
CHAMPS = {"_metier": "fleuriste", "m-fleuriste": True, "_modele": "V01A-fleuriste.html", "nom": "Fleurs Essai", "ville": "Rouen",
          "adresse": "12 rue Jeanne d'Arc", "tel": "02 35 12 34 56", "s1": "Bouquets du jour", "s2": "Mariages", "s3": "Deuil", "s4": "Plantes vertes",
          "o-tarifs": True, "o-galerie": True, "af-photos-mine": True, "af-photos-liste": json.dumps([P1]), "af-contact": "contact@fleurs-essai.fr"}
BLOCS = [{"id": "b1", "pg": "", "t": "Nos ateliers du samedi", "x": "Composez votre bouquet.\nDeux heures, café compris. <b>Pas gras</b>", "p": [P2, P3]},
         {"id": "b2", "pg": "cours-enfants", "t": "Dès 6 ans", "x": "Un mercredi sur deux.", "p": [P4]}]
PAGES = [{"s": "cours-enfants", "o": "Cours enfants"}]
echecs = 0


def ok(cond, nom):
    global echecs
    print(("ok   - " if cond else "ECHEC - ") + nom)
    echecs += not cond


async def servir(route):
    chemin = re.sub(r"[?#].*", "", route.request.url.split("hood-web.com", 1)[1]) or "/index.html"
    fichier = os.path.normpath(os.path.join(RACINE, chemin.lstrip("/")))
    if not os.path.isfile(fichier) and os.path.isfile(fichier + ".html"):
        fichier += ".html"
    if not fichier.startswith(RACINE) or not os.path.isfile(fichier):
        return await route.fulfill(status=404, body="")
    with open(fichier, "rb") as f:
        await route.fulfill(status=200, body=f.read(), content_type=mimetypes.guess_type(fichier)[0] or "application/octet-stream")


async def preparer(ctx):
    pixel = base64.b64decode("R0lGODlhAQABAIAAAMLCwgAAACH5BAAAAAAALAAAAAABAAEAAAICRAEAOw==")
    await ctx.route("**/*", lambda r: r.abort())
    await ctx.route("https://hood-web.com/**", servir)
    await ctx.route("https://*.pages.dev/photos/**", lambda r: r.fulfill(status=200, body=pixel, content_type="image/gif"))


async def construire(nav, champs, photos):
    """Comme le navigateur de Cloudflare : ouvrir, ajouter le script, attendre #hood-construit, lire la page."""
    ctx = await nav.new_context(viewport={"width": 1280, "height": 900})
    await preparer(ctx)
    page = await ctx.new_page()
    await page.goto("https://hood-web.com/maquette.html?livrer=1&serveur=1", wait_until="load")
    d = json.dumps({"champs": champs, "photos": photos, "mentions": MENTIONS, "editeur": EDITEUR}, ensure_ascii=False).replace("<", "\\u003c")
    await page.add_script_tag(content=f"window.hoodServeur({d})")
    await page.wait_for_selector("#hood-construit", timeout=45000, state="attached")
    contenu = await page.content()
    await ctx.close()
    m = re.search(r'<pre id="hood-construit"[^>]*>([A-Za-z0-9+/=\s]+)</pre>', contenu)
    return json.loads(base64.b64decode(m.group(1)).decode("utf-8")), len(contenu)


FAUX_COMPTE = """
window.__appels=[];window.__site=%s;window.__reponses=[];
Object.defineProperty(window,'HOOD_COMPTE',{configurable:true,get(){return window.__c},set(v){window.__c=v;setTimeout(()=>{},0)}});
document.addEventListener('DOMContentLoaded',()=>{});
"""


async def ouvrir_client(nav, site, mobile=False):
    ctx = await nav.new_context(viewport={"width": 390, "height": 844} if mobile else {"width": 1360, "height": 900}, has_touch=mobile, is_mobile=mobile)
    await preparer(ctx)
    page = await ctx.new_page()
    erreurs = []
    page.on("pageerror", lambda e: erreurs.append(str(e)))

    async def compte(route):
        with open(os.path.join(RACINE, "compte.js"), encoding="utf-8") as f:
            js = f.read()
        js += ("\n;(()=>{const C=window.HOOD_COMPTE;window.__appels=[];window.__reponses=[];let n=0;C.monSite=async p=>{window.__appels.push(['monSite',p]);return %s};"
               "C.deposerPhotoSite=async(p,f)=>{window.__appels.push(['photo',p,f.type]);return {fichier:'photo-176588000001'+(n++)+'-zz12zz.jpg'}};"
               "C.enregistrer=async()=>{window.__appels.push(['enregistrer']);return 'ok'};C.lireLocal=async()=>null;"
               "C.modifierSite=async(a,p,x)=>{window.__appels.push([a,p,x]);return window.__reponses.shift()}})();") % json.dumps(site)
        await route.fulfill(status=200, body=js, content_type="text/javascript")
    await ctx.route("**/compte.js*", compte)
    await page.goto(f"https://hood-web.com/maquette?modifier=1&projet={PROJET}", wait_until="load")
    return ctx, page, erreurs


async def capture(page, nom):
    if CAPTURES:
        os.makedirs(CAPTURES, exist_ok=True)
        await page.screenshot(path=os.path.join(CAPTURES, nom + ".png"))


async def principal():
    async with async_playwright() as p:
        options = {"args": ["--no-sandbox"]}
        if os.environ.get("CHROME"):
            options["executable_path"] = os.environ["CHROME"]
        nav = await p.chromium.launch(**options)

        # 1. Construction par le serveur
        simple, _ = await construire(nav, CHAMPS, [P1])
        ok(simple["ok"] and sorted(simple["fichiers"]) == ["/confidentialite.html", "/mentions-legales.html"], f"Serveur : site simple construit {simple.get('problemes') or ''}")
        h1 = re.search(r"<h1[^>]*>(.*?)</h1>", simple["html"], re.S).group(1)
        h1 = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", h1)).strip()
        champs = {**CHAMPS, "af-blocs": json.dumps(BLOCS), "af-pages": json.dumps(PAGES), "af-gal-plus": json.dumps([P2, P4]),
                  "af-retouches": json.dumps([{"k": "titre:0", "avant": h1, "apres": "Des fleurs & de la joie"}])}
        s, taille = await construire(nav, champs, [P1, P2, P3, P4])
        ok(s["ok"], f"Serveur : site avec retouche, galerie, bloc et page {s.get('problemes') or ''}")
        html = s.get("html", "")
        ok("Des fleurs &amp; de la joie" in html, "Serveur : la retouche est appliquée")
        ok("Nos ateliers du samedi" in html and "&lt;b&gt;Pas gras&lt;/b&gt;" in html and "<b>Pas gras" not in html, "Serveur : bloc sur l'accueil, une balise reste du texte")
        ok(html.count("photos/" + P2) >= 2 and sorted(s["photos"]) == sorted([P1, P2, P3, P4]), "Serveur : photos du bloc et de la galerie")
        pg = s["fichiers"].get("/cours-enfants.html", "")
        ok("Dès 6 ans" in pg and "photos/" + P4 in pg and "<footer" in pg and "mentions-legales.html" in pg and "Nos ateliers du samedi" not in pg, "Serveur : la page en plus, avec le menu et le bas de page du site")
        ok(len(re.findall(r'href="cours-enfants\.html"', html)) >= 2 and "Cours enfants" in html, "Serveur : l'onglet dans le menu et le lien en bas de page")
        ok('href="#' not in re.sub(r'href="#hood-', "", pg) and "data-hood-tete" not in html + pg, "Serveur : les liens de la page ramènent à l'accueil")
        ok("<title>Cours enfants · Fleurs Essai</title>" in pg and taille < 3_000_000, "Serveur : titre de la page, réponse légère")
        ok("data-hood-a-completer" not in html + pg and "supabase" not in html, "Serveur : rien à compléter, rien de HOOD")
        r, _ = await construire(nav, {"nom": "x"}, [])
        ok(r["ok"] is False and r["problemes"], "Serveur : réponses illisibles, refusé proprement")

        # 2. Éditeur du client
        site = {"projet": PROJET, "domaine": "fleurs-essai.fr", "modifiable": True, "publications_restantes": 3, "prochaine_le": None,
                "adresse_photos": "https://site-fleurs-essai-fr.pages.dev/photos/", "champs": {**CHAMPS, "af-blocs": json.dumps(BLOCS[:1])}}
        ctx, page, erreurs = await ouvrir_client(nav, site)
        await page.wait_for_selector('[data-aq="modif"]:not([hidden])', timeout=15000)
        await page.wait_for_timeout(1500)
        visible = await page.evaluate("() => [...document.querySelectorAll('.aq:not([hidden])')].map(x => x.dataset.aq).join()")
        texte = await page.inner_text('[data-aq="modif"]')
        ok(visible == "modif" and "Il vous reste 3 publications" in texte and await page.is_disabled("#md-publier"), "Éditeur : un écran, une ligne d'explication, rien à publier")
        ok(not re.search(r"domaine|mentions|payer|290", texte, re.I), "Éditeur : ni domaine, ni mentions légales, ni paiement")
        boutons = await page.eval_on_selector_all("#md-choix button", "l => l.map(x => x.textContent)")
        ok(boutons[0] == "Photos" and {"Horaires", "Prix", "Coordonnées", "Vos blocs"} <= set(boutons), f"Éditeur : zones proposées {boutons}")
        await capture(page, "1-editeur-ordinateur")

        await page.click('[data-md="coordonnees"]')
        await page.fill("#tel", "12")
        await page.click("#af-back")
        ok("10 chiffres" in await page.inner_text("#err"), "Éditeur : un numéro incomplet est signalé")
        await page.fill("#tel", "02 35 00 11 22")
        await page.click("#af-back")
        ok("Téléphone : 02 35 00 11 22" in await page.inner_text("#md-liste") and not await page.is_disabled("#md-publier"), "Éditeur : la liste des changements")

        await page.click('[data-md="horaires"]')
        await page.check("#af-horaires-write", force=True)
        await page.click("#af-back")
        ok("au moins un jour" in await page.inner_text("#err"), "Éditeur : des horaires sans aucun jour, signalé")
        await page.check("#af-h-0", force=True)
        await page.click("#af-back")
        f = page.frame(name="frame")
        await f.wait_for_selector("h1[data-hood-edit]", state="attached", timeout=15000)
        await page.wait_for_timeout(800)
        await f.evaluate("() => document.querySelector('h1[data-hood-edit]').click()")
        large = await page.evaluate("() => document.querySelector('[data-aq=\"modif\"]').getBoundingClientRect().width")
        await page.fill("#rt-txt", "Fleuriste à Rouen pour tous vos bouquets, mariages")
        await page.click("#rt-ok")
        ok(await page.evaluate("() => document.querySelector('[data-aq=\"modif\"]').getBoundingClientRect().width") <= large + 1, "Éditeur : un changement au texte long n'élargit pas la colonne")
        deborde = await page.evaluate("() => { const c = document.querySelector('[data-aq=\"modif\"]').getBoundingClientRect().right; return [...document.querySelectorAll('#md-liste li, #md-liste span')].some(x => x.getBoundingClientRect().right > c + 1 || x.scrollWidth > x.clientWidth + 1 && getComputedStyle(x).overflow === 'hidden') }")
        ok(not deborde, "Éditeur : la ligne d'un changement reste dans la colonne, sans être coupée")
        await f.wait_for_selector("h1[data-hood-edit]", state="attached")
        await page.wait_for_timeout(800)
        await f.evaluate("() => document.querySelector('h1[data-hood-edit]').click()")
        await page.fill("#rt-txt", "Fleuriste à Rouen")
        await page.click("#rt-ok")
        await page.click('[data-md="blocs"]')
        await page.fill('.md-bloc textarea', "mot " * 151)
        await page.click("#af-back")
        ok("150 au maximum" in await page.inner_text("#err"), "Éditeur : 151 mots dans un bloc, refusé")
        await page.fill('.md-bloc textarea', "Un texte plus court.")
        await page.click("#af-back")
        appels = await page.evaluate("() => window.__appels")
        ok([a[0] for a in appels] == ["monSite"], "Éditeur : rien n'est enregistré ni publié avant « Publier »")

        await page.evaluate("() => { window.__reponses = [{resultat:'refusee',problemes:['boutons sans destination : « Réserver » (donner le lien, le numéro)']}, null, {motif:'plafond_mois',prochaine_le:'2027-01-01'}, {resultat:'ok',restantes:2}] }")
        await page.click("#md-publier")
        await page.wait_for_selector("#md-msg.ko")
        m = await page.inner_text("#md-msg")
        ok("Un bouton ne mène nulle part : « Réserver »" in m and "rien n'est décompté" in m, "Éditeur : refus expliqué en mots simples")
        await page.click("#md-publier"); await page.wait_for_function("() => /souci de notre côté/.test(document.getElementById('md-msg').textContent)")
        ok(True, "Éditeur : panne de notre côté, dite simplement")
        await page.click("#md-publier"); await page.wait_for_function("() => /1 janvier/.test(document.getElementById('md-msg').textContent)")
        ok(await page.is_disabled("#md-publier"), "Éditeur : plus de publication ce mois-ci, avec la date de la prochaine")
        await capture(page, "2-plafond")
        patch = (await page.evaluate("() => window.__appels"))[1]
        x = patch[2]["champs"]
        if os.environ.get("PATCH"):  # à rejouer dans la base : supabase/tests/72_modifications_historique.sql du dépôt Hood
            with open(os.environ["PATCH"], "w", encoding="utf-8") as h:
                h.write(json.dumps(x, ensure_ascii=False, indent=1))
        ok(patch[0] == "publier" and patch[1] == PROJET and x["tel"] == "02 35 00 11 22" and x["af-horaires-write"] is True and x["af-h-0-a"] == "09:00", "Publier : téléphone et horaires complets")
        ok(json.loads(x["af-retouches"])[0]["apres"] == "Fleuriste à Rouen" and json.loads(x["af-blocs"])[0]["x"] == "Un texte plus court.", "Publier : retouche et bloc")
        ok(not [k for k in x if re.search(r"tit|legal|domaine|modele|photos|email|^nom$", k)], f"Publier : seulement ce qui a changé {sorted(x)[:4]}…")
        ok(not erreurs, f"Éditeur : aucune erreur dans la page {erreurs[:1]}")
        await ctx.close()

        # Téléphone, photos, publication réussie
        ctx, page, erreurs = await ouvrir_client(nav, site, mobile=True)
        await page.wait_for_selector('[data-aq="modif"]:not([hidden])', timeout=15000)
        await page.wait_for_timeout(1200)
        await capture(page, "3-editeur-telephone")
        large = await page.evaluate("() => document.documentElement.scrollWidth - innerWidth")
        ok(large <= 1, f"Téléphone : rien ne dépasse de l'écran ({large} px)")
        await page.click('[data-md="photos"]')
        await page.wait_for_timeout(1500)
        ok(await page.is_visible("#md-gal"), "Photos : « Ajouter des photos à votre galerie » est proposé")
        grande = await page.evaluate("""async () => { const c = document.createElement('canvas'); c.width = 1200; c.height = 800; c.getContext('2d').fillRect(0, 0, 1200, 800);
            return c.toDataURL('image/jpeg').split(',')[1] }""")
        await page.set_input_files("#md-gal-f", files=[{"name": "a.jpg", "mimeType": "image/jpeg", "buffer": base64.b64decode(grande)}])
        await page.wait_for_function("() => document.querySelectorAll('#md-gal .th').length === 1")
        await page.wait_for_timeout(1200)
        f = page.frame(name="frame")
        ok(await f.evaluate("() => document.querySelectorAll('[data-hood=\"galerie-plus\"]').length") == 1, "Photos : la photo ajoutée se voit tout de suite dans la galerie")
        await capture(page, "4-photos-telephone")
        await page.click("#af-back")
        await page.evaluate("() => { window.__reponses = [{resultat:'ok',restantes:2}] }")
        await page.click("#md-publier")
        await page.wait_for_function("() => /C'est en ligne/.test(document.getElementById('md-msg').textContent)")
        ok("Il vous reste 2 publications" in await page.inner_text("#md-reste") and await page.is_disabled("#md-publier"), "Publier : en ligne, compteur à jour, plus rien à publier")
        await capture(page, "5-publie-telephone")
        ok(not erreurs, f"Téléphone : aucune erreur dans la page {erreurs[:1]}")
        await ctx.close()

        # 3. Pas modifiable : retour à l'espace
        ctx, page, _ = await ouvrir_client(nav, {"modifiable": False, "motif": "eteint", "champs": None})
        await page.wait_for_url("**/espace*", timeout=10000)
        ok(True, "Site pas modifiable : retour à l'espace client")
        await ctx.close()

        # 4. Équipe
        for origine, attendu in ((PILOTAGE, True), ("https://ailleurs.fr", False)):
            ctx = await nav.new_context(viewport={"width": 1360, "height": 900})
            await preparer(ctx)
            html = ("<!doctype html><meta charset=utf-8><body style='margin:0'><script>window.recus=[];"
                    "const f=document.createElement('iframe');f.src='https://hood-web.com/maquette.html?modifier=1&equipe=1';f.style.cssText='width:1350px;height:890px;border:0';document.body.append(f);"
                    "addEventListener('message',e=>{const m=e.data;recus.push(m);if(m.hood==='edite')f.contentWindow.postMessage({hood:'reponse',id:m.id,r:{resultat:'ok'}},'https://hood-web.com')});"
                    "window.envoyer=m=>f.contentWindow.postMessage(m,'https://hood-web.com')</script>")

            async def hote(route, page_hote=html):
                await route.fulfill(status=200, body=page_hote, content_type="text/html")
            await ctx.route(origine + "/**", lambda route: hote(route))
            page = await ctx.new_page()
            await page.goto(origine + "/", wait_until="load")
            await page.wait_for_timeout(1500)
            f = [x for x in page.frames if "maquette" in x.url][0]
            await page.evaluate("""m => { const pixel = Uint8Array.from(atob('R0lGODlhAQABAIAAAMLCwgAAACH5BAAAAAAALAAAAAABAAEAAAICRAEAOw=='), c => c.charCodeAt(0)).buffer;
                m.photos = m.photos.map(fichier => ({ fichier, octets: pixel })); window.envoyer(m) }""", {"hood": "editer", "photos": [P1, P2, P3, P4], "domaine": "fleurs-essai.fr", "champs": CHAMPS, "adresse_photos": site["adresse_photos"], "blocs": BLOCS, "pages": PAGES,
                                "lignes": [{"quoi": "Un texte", "ou": "Sous le titre", "texte": "Ouvert <i>tous</i> les jours"}], "recues": [P2]})
            if not attendu:
                await page.wait_for_timeout(2500)
                ok(not await f.evaluate("() => document.body.classList.contains('modifier')"), "Équipe : une autre origine que le pilotage est ignorée")
                await ctx.close()
                continue
            await f.wait_for_selector('[data-aq="modif"]:not([hidden])', timeout=15000)
            await page.wait_for_timeout(1200)
            ok("Page en plus" in await f.inner_text("#md-liste") and not await f.is_disabled("#md-publier"), "Équipe : le bloc et la page demandés sont déjà posés")
            ok("Ouvert <i>tous</i> les jours" in await f.inner_text("#md-demande"), "Équipe : la demande du client est affichée, telle quelle")
            cadre = f.child_frames[0]
            await cadre.wait_for_selector("[data-hood-edit^='photo:']", state="attached")
            await cadre.evaluate("() => document.querySelector(\"[data-hood-edit^='photo:']\").click()")
            await f.click("[data-recue]")
            await page.wait_for_timeout(1500)
            ok("nouvelle photo" in await f.inner_text("#md-liste"), "Équipe : la photo reçue se pose d'un clic")
            await capture(page, "6-equipe")
            await f.click("#md-publier")
            await f.wait_for_function("() => /C'est en ligne/.test(document.getElementById('md-msg').textContent)")
            m = await page.evaluate("() => recus.find(x => x.hood === 'edite')")
            ok(json.loads(m["patch"]["af-pages"]) == PAGES and len(json.loads(m["patch"]["af-blocs"])) == 2, "Équipe : le pilotage reçoit les changements")
            await ctx.close()
        await nav.close()
    print("\nBilan :", "tout est bon" if not echecs else f"{echecs} échec(s)")
    return 1 if echecs else 0


sys.exit(asyncio.run(principal()))
