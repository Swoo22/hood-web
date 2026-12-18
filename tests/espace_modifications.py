"""HOO-273 et HOO-275 : l'espace client d'un site en ligne. Sans rien envoyer : la base et la fonction serveur sont imitées.

1. Tout est éteint : l'espace client reste comme avant.
2. « Modifier mon site », publications restantes, demandes en cours, historique détaillé, retour en arrière confirmé, avec la date de la version remise.
3. « Faites-le pour moi » : prix calculé en direct, changements offerts déduits, ce qui manque est dit avant de payer, demande envoyée dans le format de la base.
4. Retour de Stripe, plusieurs sites, téléphone.

Lancer :  python3 tests/espace_modifications.py   (CAPTURES=dossier pour garder des images)
"""
import asyncio
import base64
import json
import os
import sys

from playwright.async_api import async_playwright

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAPTURES = os.environ.get("CAPTURES")
A, B = "11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"
SITE = {"projet": A, "domaine": "fleurs-essai.fr", "modifiable": True, "publications_restantes": 3, "prochaine_le": None, "retour_possible": True,
        "historique": [{"le": "2026-12-20T10:00:00Z", "par": "vous", "retour": False, "resume": "Horaires, 1 texte <b>x</b>",
                        "details": [{"quoi": "Texte", "avant": "Fleuriste à Rouen", "apres": "Fleuriste à Rouen <i>7 jours</i>"}, {"quoi": "Photo"}]}],
        "retour_prevu": {"depart": True, "enleve_hood": False, "le": "2026-12-16T09:05:00Z"}}
DEM = {"possible": True, "offerts": {"jusquau": "2027-01-15", "restants": 1}, "prix": {"changement": 1500, "bloc": 4500, "page": 12000}, "pages": [],
       "demandes": [{"le": "2026-12-18T10:00:00Z", "statut": "a_faire", "montant_centimes": 4500, "changements": 0, "blocs": 1, "pages": 0, "echeance_le": "2026-12-21T10:00:00Z", "lignes": [{"n": "bloc", "t": "Nos <b>ateliers</b>"}]}]}
ESPACE = {"email": "gerant@fleurs-essai.fr", "projet": {"id": A, "statut": "paye", "maj_le": "2026-12-16T10:00:00Z", "reponses": {"champs": {"nom": "Fleurs Essai", "domaine": "fleurs-essai"}}}, "projets": [], "factures": []}
echecs = 0


def ok(cond, nom):
    global echecs
    print(("ok   - " if cond else "ECHEC - ") + nom)
    echecs += not cond


async def ouvrir(nav, site, dem, espace=ESPACE, suite="", mobile=False):
    ctx = await nav.new_context(viewport={"width": 390, "height": 844} if mobile else {"width": 1100, "height": 900}, is_mobile=mobile, has_touch=mobile)

    async def servir(route):
        chemin = route.request.url.split("hood-web.com", 1)[1].split("?")[0].split("#")[0].lstrip("/")
        f = os.path.join(RACINE, chemin)
        if not os.path.isfile(f):
            f += ".html"
        if not os.path.isfile(f) or not f.endswith((".html", ".js")):
            return await route.fulfill(status=404, body="")
        with open(f, encoding="utf-8") as h:
            corps = h.read()
        if chemin == "compte.js":
            corps += (";(()=>{const C=window.HOOD_COMPTE;window.__a=[];window.__r=[];let n=0;C.pret=async()=>{};C.monParrainage=async()=>null;C.monEspace=async()=>(%s);"
                      "C.monSite=async p=>{__a.push(['site',p]);return %s};C.mesDemandes=async()=>(%s);C.deposerPhotoSite=async(p,f)=>({fichier:'photo-176588000001'+(n++)+'-zz12zz.jpg'});"
                      "C.modifierSite=async(a,p,x)=>{__a.push([a,p,x]);return __r.shift()}})();") % (json.dumps(espace), json.dumps(site), json.dumps(dem))
        await route.fulfill(status=200, body=corps, content_type="text/javascript" if chemin.endswith(".js") else "text/html")
    await ctx.route("**/*", lambda r: r.abort())
    await ctx.route("https://hood-web.com/**", servir)

    async def stripe(route):
        await route.fulfill(status=200, body="page de paiement", content_type="text/html")
    await ctx.route("https://checkout.stripe.com/**", stripe)
    page = await ctx.new_page()
    page.erreurs = []
    page.on("pageerror", lambda e: page.erreurs.append(str(e)))
    await page.goto("https://hood-web.com/espace" + suite, wait_until="load")
    await page.wait_for_selector("#espace:not([hidden])")
    await page.wait_for_timeout(400)
    return ctx, page


async def capture(page, nom):
    if CAPTURES:
        os.makedirs(CAPTURES, exist_ok=True)
        await page.screenshot(path=os.path.join(CAPTURES, nom + ".png"), full_page=True)


async def principal():
    async with async_playwright() as p:
        options = {"args": ["--no-sandbox"]}
        if os.environ.get("CHROME"):
            options["executable_path"] = os.environ["CHROME"]
        nav = await p.chromium.launch(**options)

        for site, dem, nom in ((None, None, "la base ne connaît pas encore l'outil"), ({**SITE, "modifiable": False, "motif": "eteint", "retour_possible": False, "historique": []}, {**DEM, "possible": False, "demandes": []}, "outil éteint")):
            ctx, page = await ouvrir(nav, site, dem)
            t = await page.inner_text("#projet")
            ok("Votre site est en ligne sous 72 heures" in t and "Modifier mon site" not in t and "Faites-le" not in t and not page.erreurs, f"Comme avant : {nom}")
            await ctx.close()

        ctx, page = await ouvrir(nav, SITE, DEM)
        t = await page.inner_text("#projet")
        ok("Il vous reste 3 publications ce mois-ci" in t and "1 changement offert jusqu'au 15 janvier" in t and "72 heures après votre paiement" not in t, "Modifier, publications restantes, changement offert")
        ok(await page.get_attribute("#ms-modifier", "href") == f"/maquette?modifier=1&projet={A}", "« Modifier mon site » ouvre l'éditeur")
        t = await page.inner_text("#ms-encours")
        ok("1 bloc" in t and "Nos <b>ateliers</b>" in t and "au plus tard le 21 décembre" in t and "45 €" in t, "Demandes en cours : visibles sans rien ouvrir, avec ce qui a été demandé")
        await page.click(".hist summary")
        t = await page.inner_text(".hist")
        ok("<b>x</b>" in t and "« Fleuriste à Rouen <i>7 jours</i> », avant : « Fleuriste à Rouen »" in t and "Photo" in t and "par vous" in t and " h 00" in t, "Historique : ce qui a changé, avant et après, avec l'heure ; rien n'est interprété")
        await capture(page, "5-espace-historique")
        await page.evaluate("() => { __r = [{motif:'en_cours'},{resultat:'ok',restantes:3}] }")
        retours = "() => __a.filter(a => a[0] === 'retour').length"
        await page.click("#ms-retour")
        t = await page.inner_text("#ms-sur")
        ok(await page.evaluate(retours) == 0 and "la version de départ, du 16 décembre à" in t and "ne compte pas" in t and "disparaît" not in t, "Retour en arrière : la version remise est nommée, un seul clic ne fait rien")
        await capture(page, "6-retour")
        await page.click("#ms-non")
        ok(not await page.is_visible("#ms-sur") and await page.evaluate(retours) == 0, "Retour en arrière : « Annuler » referme, rien n'est envoyé")
        await page.click("#ms-retour"); await page.click("#ms-oui")
        await page.wait_for_function("() => /Réessayez dans une minute/.test(document.getElementById('ms-info').textContent)")
        await page.click("#ms-retour"); await page.click("#ms-oui")
        await page.wait_for_function("() => /version de départ, du 16 décembre.* est en ligne/.test(document.getElementById('ms-info').textContent)")
        ok(await page.evaluate(retours) == 2, "Retour en arrière : confirmé, puis en ligne")
        await ctx.close()

        # Déjà revenu une fois : on ne laisse pas croire que le bouton refait la même chose.
        ctx, page = await ouvrir(nav, {**SITE, "historique": [{"le": "2026-12-21T10:00:00Z", "par": "vous", "retour": True, "resume": "1 texte"}] + SITE["historique"]}, DEM)
        t = await page.inner_text("#ms-retour"); await page.click("#ms-retour")
        ok(t == "Revenir encore en arrière" and "encore plus loin" in await page.inner_text("#ms-sur"), "Retour en arrière : après un premier retour, le bouton dit qu'il remonte encore plus loin")
        await ctx.close()

        # HOO-273 (relecture de Justine, 17 déc.) : la dernière version vient de HOOD (demande payée) : le client est prévenu avant de confirmer.
        par_hood = {"historique": [{"le": "2026-12-21T10:00:00Z", "par": "HOOD", "retour": False, "resume": "1 bloc"}] + SITE["historique"]}
        for site, nom in (({**SITE, **par_hood, "retour_prevu": {**SITE["retour_prevu"], "enleve_hood": True}}, "base à jour"), ({**SITE, **par_hood, "retour_prevu": None}, "base pas encore à jour")):
            ctx, page = await ouvrir(nav, site, DEM)
            await page.click("#ms-retour")
            t = await page.inner_text("#ms-sur")
            ok("faite par HOOD" in t and "disparaît de votre site" in t and await page.evaluate(retours) == 0, f"Retour en arrière : avertissement quand la dernière version vient de HOOD ({nom})")
            if nom == "base à jour":
                await ctx.close()

        await page.click("#ms-demander")
        ok(await page.is_visible('[data-c="0.c"]') and await page.locator(".dem select").count() == 1, "« Faites-le pour moi » s'ouvre prêt à écrire un changement")
        await page.click('[data-plus="page"]')
        ok(await page.locator("#ms-form .dem").count() == 1 and "120 €" in await page.inner_text("#dem-total"), "Une page seule : le changement resté vide s'en va")
        await page.click('[data-retirer="0"]'); await page.click('[data-plus="changement"]')
        ok(not await page.is_visible("#dem-cgv") and "Rien à payer" in await page.inner_text("#ms-form"), "À 0 € : aucune case à cocher")
        ok("0 €" in await page.inner_text("#dem-total") and await page.inner_text("#dem-ok") == "Envoyer ma demande", "Prix : le changement offert est gratuit")
        await page.click('[data-plus="changement"]'); await page.click('[data-plus="bloc"]'); await page.click('[data-plus="page"]')
        ok("180 €" in await page.inner_text("#dem-total") and "Payer 180 €" in await page.inner_text("#dem-ok") and await page.is_visible("#dem-cgv"), "Prix : 1 changement payé, 1 bloc, 1 page = 180 €")
        msg = lambda: page.inner_text("#dem-msg")
        await page.click("#dem-ok")
        ok("Quel texte, et où" in await msg(), "Ce qui manque est dit, rien ne part")
        await page.fill('[data-c="0.ou"]', "Le texte sous le titre"); await page.fill('[data-c="0.c"]', "mot " * 151); await page.click("#dem-ok")
        ok("151 mots : 150 au plus" in await msg(), "151 mots : refusé")
        await page.fill('[data-c="0.c"]', "Ouvert tous les jours.")
        await page.select_option('[data-c="1.q"]', "photo"); await page.fill('[data-c="1.ou"]', "La grande photo d'accueil")
        img = await page.evaluate("() => { const c = document.createElement('canvas'); c.width = 1200; c.height = 800; return c.toDataURL('image/jpeg').split(',')[1] }")
        petite = await page.evaluate("() => { const c = document.createElement('canvas'); c.width = 300; c.height = 200; return c.toDataURL('image/jpeg').split(',')[1] }")
        fichier = lambda b: [{"name": "a.jpg", "mimeType": "image/jpeg", "buffer": base64.b64decode(b)}]
        await page.set_input_files('[data-photo="1"]', files=fichier(petite)); await page.wait_for_function("() => /trop petite/.test(document.getElementById('dem-msg').textContent)")
        ok(True, "Photo trop petite : refusée avec sa taille")
        await page.set_input_files('[data-photo="1"]', files=fichier(img)); await page.wait_for_selector(".ph img")
        await page.fill('[data-c="2.t"]', "Nos ateliers"); await page.fill('[data-c="2.x"]', "Voir www.site.fr"); await page.click("#dem-ok")
        ok("Retirez le lien" in await msg(), "Lien dans un bloc : refusé")
        await page.fill('[data-c="2.x"]', "Deux heures.\nCafé compris.")
        await page.fill('[data-c="3.o"]', "Cours enfants"); await page.fill('[data-c="3.b.0.t"]', "Dès 6 ans"); await page.fill('[data-c="3.b.0.x"]', "Un mercredi sur deux.")
        await page.click("#dem-ok")
        ok("Cochez la case" in await msg(), "Les CGV doivent être acceptées")
        await capture(page, "7-demande-ordinateur")
        await page.check("#dem-cgv")
        await page.evaluate("() => { __r = [{motif:'ligne_refusee',rang:3},{url:'https://checkout.stripe.com/c/essai'}] }")
        await page.click("#dem-ok"); await page.wait_for_function("() => /La partie 3/.test(document.getElementById('dem-msg').textContent)")
        envoye = [a for a in await page.evaluate("() => __a") if a[0] == "demander"][0]
        ok(envoye[2] == {"montant": 18000, "cgv": "v3-2026-12-16", "lignes": [
            {"n": "changement", "q": "texte", "ou": "Le texte sous le titre", "c": "Ouvert tous les jours."},
            {"n": "changement", "q": "photo", "ou": "La grande photo d'accueil", "p": "photo-1765880000010-zz12zz.jpg"},
            {"n": "bloc", "pg": "", "t": "Nos ateliers", "x": "Deux heures.\nCafé compris.", "p": []},
            {"n": "page", "o": "Cours enfants", "b": [{"t": "Dès 6 ans", "x": "Un mercredi sur deux.", "p": []}]}]}, "Demande envoyée dans le format de la base")
        with open(os.environ["DEMANDE"], "w", encoding="utf-8") if os.environ.get("DEMANDE") else open(os.devnull, "w") as h:
            h.write(json.dumps(envoye[2]["lignes"], ensure_ascii=False))
        ok(not page.erreurs, f"Aucune erreur dans la page {page.erreurs[:1]}")
        await page.click("#dem-ok"); await page.wait_for_url("https://checkout.stripe.com/**")
        ok(True, "Paiement : page de Stripe ouverte")
        await ctx.close()

        # Offert : pas de paiement. Téléphone.
        ctx, page = await ouvrir(nav, {**SITE, "publications_restantes": 0, "prochaine_le": "2027-01-01"}, DEM, mobile=True)
        ok("La prochaine est possible le 1 janvier" in await page.inner_text("#projet"), "Plus de publication : la date de la prochaine")
        await page.click("#ms-demander")
        await page.select_option('[data-c="0.q"]', "mentions"); await page.fill('[data-c="0.c"]', "Nouveau gérant : Paul Essai")
        ok(await page.evaluate("() => document.documentElement.scrollWidth - innerWidth") <= 1, "Téléphone : rien ne dépasse")
        await capture(page, "8-demande-telephone")
        await page.evaluate("() => { __r = [{resultat:'ok'}] }"); await page.click("#dem-ok")
        await page.wait_for_function("() => /Demande reçue/.test(document.getElementById('ms-info').textContent)")
        await page.wait_for_timeout(300)
        vu = await page.evaluate("() => { const b = document.getElementById('ms-info').getBoundingClientRect(); return b.top >= 0 && b.bottom <= innerHeight && document.activeElement.id === 'ms-info' }")
        ok(vu, "Après l'envoi, « Demande reçue » est à l'écran")
        await capture(page, "9-demande-recue-telephone")
        a = [x for x in await page.evaluate("() => __a") if x[0] == "demander"][0]
        ok(a[2]["montant"] == 0 and a[2]["lignes"] == [{"n": "changement", "q": "mentions", "c": "Nouveau gérant : Paul Essai"}], "Changement offert : envoyé sans paiement")
        await ctx.close()

        # HOO-288 : paiement abandonné. Les offerts reviennent, le prix affiché est le bon, rien n'est à recharger.
        ctx, page = await ouvrir(nav, SITE, {**DEM, "offerts": {"jusquau": "2027-01-15", "restants": 0}, "en_attente": 1})
        await page.evaluate("""() => { __r = [{resultat:'ok',rendues:1}]; const d = HOOD_COMPTE.mesDemandes; HOOD_COMPTE.mesDemandes = async p => { const x = await d(p); return {...x, en_attente: 0, offerts: {...x.offerts, restants: __a.some(a => a[0] === 'abandonner') ? 1 : 0}} } }""")
        await page.click("#ms-demander"); await page.wait_for_selector('[data-c="0.c"]')
        ok([a[0] for a in await page.evaluate("() => __a")][-1] == "abandonner" and "0 €" in await page.inner_text("#dem-total"), "Paiement abandonné : rouvrir le formulaire rend le changement offert, 0 € et pas 15 €")
        await page.fill('[data-c="0.ou"]', "Sous le titre"); await page.fill('[data-c="0.c"]', "Ouvert le lundi.")
        await page.evaluate("() => { __r = [{motif:'prix_change',montant_centimes:1500}]; HOOD_COMPTE.mesDemandes = async () => ({possible:true,offerts:{jusquau:'2027-01-15',restants:0}}) }")
        await page.click("#dem-ok"); await page.wait_for_function("() => /maintenant de 15 €/.test(document.getElementById('dem-msg').textContent)")
        ok("Payer 15 €" in await page.inner_text("#dem-ok") and await page.input_value('[data-c="0.c"]') == "Ouvert le lundi." and not await page.is_checked("#dem-cgv"), "Prix différent : le nouveau prix est dit et affiché, le texte est gardé, les CGV sont à recocher")
        ok(not page.erreurs, f"Paiement abandonné : aucune erreur {page.erreurs[:1]}")
        await ctx.close()
        ctx, page = await ouvrir(nav, SITE, DEM, suite=f"?demande=annulee&projet={A}")
        ok([a[0] for a in await page.evaluate("() => __a")][:1] == ["abandonner"] and "Vos changements offerts sont gardés" in await page.inner_text("#projet"), "Retour de Stripe sans payer : rendus avant même l'affichage")
        await ctx.close()

        # Retour de Stripe, avec plusieurs sites
        deux = {**ESPACE, "projets": [{"id": B, "nom": "Autre", "statut": "en_cours", "etape": 3, "maj_le": "2026-12-16T10:00:00Z"}, {"id": A, "nom": "Fleurs", "statut": "paye", "etape": 7, "maj_le": "2026-12-16T10:00:00Z"}]}
        ctx, page = await ouvrir(nav, SITE, DEM, espace=deux, suite=f"?demande=payee&projet={A}")
        await page.wait_for_selector("#ms-info")
        ok("Merci, c'est payé" in await page.inner_text("#projet") and "demande=" not in page.url, "Retour de Stripe : merci, sur le bon site")
        await page.click("text=Tous mes sites"); await page.click("[data-gerer]"); await page.wait_for_selector("#ms-modifier")
        ok("Merci" not in await page.inner_text("#projet") and not page.erreurs, "Plusieurs sites : « Gérer » ouvre le bon")
        await ctx.close()
        await nav.close()
    print("\nBilan :", "tout est bon" if not echecs else f"{echecs} échec(s)")
    return 1 if echecs else 0


sys.exit(asyncio.run(principal()))
