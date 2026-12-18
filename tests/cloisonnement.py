"""HOO-170 (Steve, 16 déc. 2026) : « il ne faut pas que deux clients aient des infos qui se croisent ».

Construit un site par modèle, tous à la suite dans la MÊME page (le pire cas : le pilotage, lui, ouvre une page neuve à chaque site).
Un client sur deux a rempli tous les champs, le suivant presque aucun. Vérifie que :
1. aucun site ne contient un mot, un prix, un numéro, un e-mail ou une photo d'un autre client ;
2. un site construit après d'autres est identique, à la lettre près, au même site construit dans une page neuve (échantillon) ;
3. le contrôle refuse un site qui contient un numéro, un e-mail ou une photo absents du dossier ;
4. l'outil manuel (/maquette?livrer=1) repart d'une page neuve pour chaque dossier ;
5. « Reprendre ce site » ne mélange pas le site repris avec ce qui vient d'être tapé.

Lancer :  python3 tests/cloisonnement.py
Variables : CHROME (facultatif) ; HOOD_MODELES (défaut : tous) ; INVERSE=1 (échange clients complets et clients vides).
"""
import asyncio
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
src = open(os.path.join(ICI, "pages_legales.py"), encoding="utf-8").read()
exec(compile(src[:src.index("async def main()")], "pages_legales.py", "exec"))  # servir_local, demander, PARENT, PILOTAGE, choisir
os.environ.setdefault("HOOD_MODELES", "tous")

IDS = """() => [...document.querySelectorAll('#form input,#form textarea,#form select')].filter(e => e.id && e.type !== 'file')
  .map(e => [e.id, e.tagName === 'SELECT' ? 'select' : e.type, e.name])"""
LETTRES = "bcdfghjklm"
PAS_REMPLIR = {"q", "email", "recap", "secteur", "metierAutre", "af-i", "af-dom-ext", "domaine", "parrain", "annee", "af-photos-places", "af-a-completer"}


def mot(n):  # un mot propre à chaque client, introuvable dans les modèles
    return "zwo" + "".join(LETTRES[int(c)] for c in f"{n:03d}") + "xq"


def tel(n):
    return f"06 {10 + n // 100:02d} {n % 100:02d} 47 93"


def photo(n, sorte="photo", k=0):
    return f"{sorte}-17658800{n:03d}{k:02d}-ab12cd.jpg"


def dossier(n, modele, metier, champs_page, complet):
    m, siren = mot(n), f"732{n:03d}320"
    c = {"_metier": metier, "m-" + metier: True, "_modele": modele, "nom": f"Maison {m}", "ville": "Rouen", "adresse": f"{n + 1} rue {m}", "tel": tel(n),
         "s1": f"Premier {m}", "s2": f"Second {m}", "s3": f"Tiers {m}", "s4": f"Quart {m}", "af-num-pro": "10001234567"}
    if metier == "autre":
        c["metierAutre"] = f"atelier {m}"
    if metier in ("kine", "infirmier", "sagefemme"):  # HOO-259 : honoraires obligatoires sur leur site, même pour un client presque vide
        c.update({"o-tarifs": True, "af-prix-write": True, "af-pn-0": f"Séance {m}", "af-pp-0": str(7000 + n)})
    photos = []
    if complet:
        for i, sorte, nom in champs_page:
            if i in c or i in PAS_REMPLIR or i.startswith(("m-", "t-", "af-tit", "af-legal")):
                continue
            if sorte == "checkbox":
                c[i] = True
            elif sorte in ("text", "hidden", "textarea", "search"):
                c[i] = f"Champ {m}"
        photos = [photo(n, "logo")] + [photo(n, k=k) for k in range(8)]
        c.update({"af-contact": f"{m}@{m}.fr", "af-insta": "@" + m, "af-lien-rdv": f"https://www.{m}.fr/rdv", "af-fiche-google": f"https://maps.app.goo.gl/{m}",
                  "af-logo-fichier": photos[0], "af-photos-mine": True, "af-photos-liste": json.dumps(photos[1:6]), "af-gal-plus": json.dumps([photos[6]]),
                  "af-blocs": json.dumps([{"id": "b1", "pg": "", "t": f"Bloc {m}", "x": f"Texte {m}", "p": [photos[7]]}]), "af-pages": "", "af-tarifs-liste": "",
                  "af-retouches": json.dumps([{"k": f"section:{k}", "avant": "x", "apres": f"Titre {m}"} for k in range(4)]),
                  "af-horaires-write": True, "af-prix-write": True, "af-zone-30": True, "af-depuis-plus": True, "af-eq-grand": True})
        for j in range(7):
            c.update({f"af-h-{j}": True, f"af-h-{j}-a": "07:11", f"af-h-{j}-b": "11:13", f"af-h-{j}-c": "13:17", f"af-h-{j}-d": "19:19"})
        for k in range(12):
            c.update({f"af-pn-{k}": f"Prix {m}", f"af-pp-{k}": str(7000 + n)})
    mentions = (f"Site édité par {m.upper()}, SARL au capital de 1 000 €, siège : {n + 1} RUE {m.upper()} 76000 ROUEN, SIREN {siren}. Contact : legal@{m}.fr, {tel(n)}. "
                f"Directeur de la publication : Jean {m}. Hébergeur : Cloudflare, Inc., 101 Townsend St, San Francisco, CA 94107, États-Unis, +1 (650) 319-8930.")
    editeur = {"nom": m.upper(), "adresse": f"{n + 1} RUE {m.upper()}", "siren": siren, "gerant": f"Jean {m}", "email": f"legal@{m}.fr", "tel": tel(n)}
    return {"hood": "construire", "id": f"c{n}", "champs": c, "photos": photos, "mentions": mentions, "editeur": editeur}


def tout(r):
    return "\n".join([r.get("html") or "", *(r.get("fichiers") or {}).values()])


def traces(texte, n):
    """Ce qu'un site contient d'un autre client que le client n."""
    vus = {x.lower() for x in re.findall(r"zwo[" + LETTRES + r"]{3}xq", texte, re.I)} - {mot(n)}
    vus |= {x for x in re.findall(r"(?:photo|logo)-17658800(\d{3})\d{2}-ab12cd", texte) if int(x) != n}
    vus |= {x for x in re.findall(r"(?<!\d)06[ .]?1[0-9][ .]?\d\d[ .]?47[ .]?93", texte) if re.sub(r"\D", "", x) != re.sub(r"\D", "", tel(n))}
    vus |= {x for x in re.findall(r"(?<!\d)7[  \xa0]?([0-2]\d\d)\s?€", texte) if int(x) != n}
    return sorted(vus)


async def page_neuve(nav):
    ctx = await nav.new_context(viewport={"width": 1280, "height": 900})
    await ctx.route("**/*", lambda r: r.abort())
    await ctx.route("https://hood-web.com/**", servir_local)
    await ctx.route(PILOTAGE + "/**", lambda r: r.fulfill(status=200, body=PARENT, content_type="text/html"))
    page = await ctx.new_page()
    await page.goto(PILOTAGE + "/essai")
    await page.wait_for_function("() => window.recus.some(r => r && r.hood === 'pret')", timeout=30000)
    return ctx, page


async def main():
    pb, faits, rendus, refus = [], 0, 0, {}
    async with async_playwright() as p:
        options = {"args": ["--no-sandbox"]}
        if os.environ.get("CHROME"):
            options["executable_path"] = os.environ["CHROME"]
        nav = await p.chromium.launch(**options)
        ctx, page = await page_neuve(nav)
        metiers = await page.frames[1].evaluate("""async () => { const s = {};
            for (const i of document.querySelectorAll('input[name=metier]')) { i.checked = true; i.dispatchEvent(new Event('change', { bubbles: true }));
              for (const m of window.__hood.modeles()) if (!s[m]) s[m] = i.value; } return s; }""")
        await ctx.close()
        ctx, page = await page_neuve(nav)  # les clics ci-dessus ne doivent pas servir de point de départ
        champs_page = await page.frames[1].evaluate(IDS)
        liste = [m for m in choisir() if metiers.get(m)]
        inverse, temoins = os.environ.get("INVERSE") == "1", []
        for n, modele in enumerate(liste):
            complet = (n % 2 == 0) != inverse
            d = dossier(n, modele, metiers[modele], champs_page, complet)
            r = await demander(page, d)
            faits += 1
            if not r.get("ok"):
                refus[modele] = "; ".join(r.get("problemes") or [])[:300]
                continue
            rendus += 1
            autres = traces(tout(r), n)
            if autres:
                pb.append(f"[{modele}] informations d'un autre client : " + ", ".join(autres)[:200])
            if not complet and len(temoins) < 10 and n % 20 == 1 - inverse:
                temoins.append((d, r))
        await ctx.close()
        for m, x in refus.items():
            pb.append(f"[{m}] refusé : {x}")

        # 2. Même dossier, page neuve : le résultat doit être identique.
        for d, r in temoins:
            c2, p2 = await page_neuve(nav)
            r2 = await demander(p2, d)
            await c2.close()
            if tout(r2) != tout(r):
                pb.append(f"[{d['champs']['_modele']}] le site change selon ce qui a été construit avant")
        if len(liste) > 40 and len(temoins) < 5:
            pb.append("trop peu de comparaisons avec une page neuve")

        # 3. Le contrôle refuse ce qui n'est pas dans le dossier.
        c3, p3 = await page_neuve(nav)
        d = dossier(1, "C10-salon-quartier.html", "coiffure", champs_page, False)
        for quoi, champ in (("numéro", "Appelez le 06 99 88 77 66"), ("e-mail", "Ecrivez a autre@voisin.fr")):
            faux = json.loads(json.dumps(d))
            faux["id"] = "f-" + quoi[:2]
            faux["champs"]["s1"] = champ
            # le dossier annoncé au contrôle n'a pas ce texte : on l'ôte des réponses juste après le remplissage
            await p3.frames[1].evaluate("t => { window.__avant = JSON.stringify; JSON.stringify = function (x) { return window.__avant.apply(this, arguments).split(t).join('') } }", champ)
            r = await demander(p3, faux)
            await p3.frames[1].evaluate("() => { JSON.stringify = window.__avant }")
            if r.get("ok") or "pas dans le dossier" not in "; ".join(r.get("problemes") or []):
                pb.append(f"un {quoi} étranger au dossier n'est pas refusé : {r.get('problemes')}")
        await c3.close()

        # 4. Outil manuel : deux dossiers à la suite.
        c4 = await nav.new_context(viewport={"width": 1280, "height": 900})
        await c4.route("**/*", lambda r: r.abort())
        await c4.route("https://hood-web.com/**", servir_local)
        p4 = await c4.new_page()
        await p4.goto("https://hood-web.com/maquette.html?livrer=1")
        for n, complet in ((0, True), (1, False)):
            d = dossier(n, "C10-salon-quartier.html", "coiffure", champs_page, complet)
            await p4.fill("#lv-json", json.dumps({"champs": d["champs"]}))
            await p4.click("#lv-ok")
            await p4.wait_for_function("m => /* la page se recharge entre deux dossiers : ses champs peuvent ne pas être encore là */ (document.getElementById('nom')?.value || '').includes(m) && /^Modèle/.test(document.getElementById('lv-msg')?.textContent || '')", arg=mot(n), timeout=30000)
        etat = await p4.evaluate("() => [...document.querySelectorAll('#form input,#form textarea')].map(e => e.value).join(' ') + document.querySelector('iframe#frame, #frame').srcdoc")
        if mot(0) in etat:
            pb.append("outil manuel : des réponses du premier dossier restent dans la page du second")
        if await p4.evaluate("() => sessionStorage.getItem('hood_livrer')"):
            pb.append("outil manuel : le dossier reste gardé dans le navigateur")
        await c4.close()

        # 5. Reprendre un site après avoir commencé à taper.
        c5 = await nav.new_context(viewport={"width": 1280, "height": 900})
        await c5.route("**/*", lambda r: r.abort())
        await c5.route("https://hood-web.com/**", servir_local)
        repris = {"etape": 3, "statut": "en_cours", "email": "repris@exemple.fr", "reponses": {"champs": {"_metier": "coiffure", "m-coiffure": True, "_modele": "C10-salon-quartier.html", "nom": f"Maison {mot(5)}", "ville": "Nevers"}}}

        async def compte(route):
            with open(os.path.join(RACINE, "compte.js"), encoding="utf-8") as f:
                js = f.read()
            js += ";(()=>{const C=window.HOOD_COMPTE,d=" + json.dumps(repris) + ";C.lireLocal=async()=>d;C.reprendreLocal=()=>true;C.enregistrer=async()=>'ok'})();"
            await route.fulfill(status=200, body=js, content_type="text/javascript")
        await c5.route("**/compte.js*", compte)
        p5 = await c5.new_page()
        await p5.goto("https://hood-web.com/maquette.html")
        await p5.wait_for_selector("#rp-oui", timeout=15000)
        await p5.evaluate("m => { for (const i of ['tel', 'adresse', 's1', 'af-contact', 'af-tit-nom', 'af-retouches', 'domaine']) document.getElementById(i).value = m }", mot(6))
        await p5.click("#rp-oui")
        await p5.wait_for_function("m => (document.getElementById('nom')?.value || '').includes(m)", arg=mot(5), timeout=15000)
        reste = await p5.evaluate("m => [...document.querySelectorAll('#form input,#form textarea')].filter(e => e.value.includes(m)).map(e => e.id)", mot(6))
        if reste:
            pb.append("« Reprendre ce site » garde des champs tapés avant : " + ", ".join(reste))
        await nav.close()
    if not rendus:
        pb.append("aucun site construit, l'essai ne prouve rien")
    for x in pb:
        print("ECHEC " + x)
    print(f"== cloisonnement : {faits} sites à la suite dans une page, {rendus} rendus, {len(temoins)} comparés à une page neuve, " + ("OK" if not pb else f"{len(pb)} échec(s)"))
    sys.exit(1 if pb else 0)


asyncio.run(main())
