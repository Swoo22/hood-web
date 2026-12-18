"""HOO-170 (décision de Steve, 16 déc. 2026) : aucune mention imposée à un métier, jamais celle d'un autre métier ;
le client choisit les siennes pendant la composition du site.

Vérifie, sur tous les modèles :
1. la liste proposée à chaque métier est celle des étiquettes de ses seuls modèles, plus ses cases à lui (EN_PLUS, HOO-291) ;
2. rien n'est coché d'avance ; cocher affiche, changer de métier retire ce qui ne le concerne pas ;
3. rien de coché : aucune étiquette du modèle, aucun « gratuit » sur le site ;
4. deux mentions cochées et une mention libre : elles y sont, et elles seules ;
5. une mention d'un autre métier glissée dans le dossier n'apparaît pas.

Lancer :  python3 tests/mentions_au_choix.py
Variables : CHROME (facultatif) ; HOOD_MODELES (défaut : tous).
"""
import asyncio
import html as H
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
src = open(os.path.join(ICI, "cloisonnement.py"), encoding="utf-8").read()
exec(compile(src[:src.index("\nasync def main()")], "cloisonnement.py", "exec"))  # page_neuve, dossier, tout, demander, choisir

SOIN = re.compile(r"à compléter|^(Ostéopathe|Psychologue|Sophrologue|Hypnothérapeute|Naturopathe|Réflexologue|Masseur-kinésithérapeute|Infirmier|Infirmière|Sage-femme)\b")


def etiquettes(modele):
    f = os.path.join(RACINE, "modeles", modele)
    if not os.path.isfile(f):
        return []
    with open(f, encoding="utf-8") as x:
        t = [re.sub(r"\s+", " ", H.unescape(re.sub("<[^>]+>", "", y))).strip() for y in re.findall(r'<span class="tag[^"]*"[^>]*>(.*?)</span>', x.read())]
    return [x for x in t if not SOIN.search(x)]


def affichees(site):
    site = re.sub(r"<(script|style)[\s\S]*?</\1>", "", site)
    return [re.sub(r"\s+", " ", H.unescape(re.sub("<[^>]+>", "", x))).strip() for x in re.findall(r'<span class="tag[^"]*"[^>]*>(.*?)</span>', site)]


async def main():
    pb, faits = [], 0
    with open(os.path.join(RACINE, "maquette.html"), encoding="utf-8") as x:
        s = x.read()
    EN_PLUS = json.JSONDecoder().raw_decode(s[s.index("const EN_PLUS=") + 14:])[0]  # HOO-291 : les cases ajoutées à un métier
    async with async_playwright() as p:
        options = {"args": ["--no-sandbox"]}
        if os.environ.get("CHROME"):
            options["executable_path"] = os.environ["CHROME"]
        nav = await p.chromium.launch(**options)
        ctx = await nav.new_context(viewport={"width": 1280, "height": 900})
        await ctx.route("**/*", lambda r: r.abort())
        await ctx.route("https://hood-web.com/**", servir_local)
        q = await ctx.new_page()
        await q.goto("https://hood-web.com/maquette.html")
        etat = await q.evaluate("""() => { const o = {}; for (const i of document.querySelectorAll('input[name=metier]')) {
            i.checked = true; i.dispatchEvent(new Event('change', { bubbles: true }));
            const c = [...document.querySelectorAll('#opts-mentions input')];
            o[i.value] = { modeles: window.__hood.modeles(), liste: c.map(x => x.dataset.mention), coches: c.filter(x => x.checked).length, champ: document.getElementById('af-mentions').value } } return o }""")
        metiers = {}
        for m, e in etat.items():
            if e["coches"] or json.loads(e["champ"])["l"]:
                pb.append(f"[{m}] une mention est cochée d'avance")
            if m == "autre":
                continue
            for x in e["modeles"]:
                metiers.setdefault(x, m)
            attendu = {t for x in e["modeles"] for t in etiquettes(x)} | set(EN_PLUS.get(m, []))
            if set(e["liste"]) != attendu:
                pb.append(f"[{m}] liste proposée différente de ses modèles : en trop {sorted(set(e['liste']) - attendu)}, manque {sorted(attendu - set(e['liste']))}")
        # 2. À l'écran : cocher, puis changer de métier.
        r = await q.evaluate("""async () => { const choisir = m => { const i = document.getElementById('m-' + m); i.checked = true; i.dispatchEvent(new Event('change', { bubbles: true })) };
            const coche = t => { const i = [...document.querySelectorAll('#opts-mentions input')].find(x => x.dataset.mention === t); i.checked = true; i.dispatchEvent(new Event('change', { bubbles: true })) };
            const site = () => new Promise(ok => setTimeout(() => ok([...document.getElementById('frame').contentDocument.querySelectorAll('[data-hood-etiquette]')].map(x => x.textContent)), 1500));
            choisir('electricien'); coche('Devis gratuit'); coche('Attestation Consuel'); const a = await site();
            choisir('plombier'); const b = await site(); choisir('coiffure'); const c = await site(); return { a, b, c } }""")
        if r != {"a": ["Devis gratuit", "Attestation Consuel"], "b": ["Devis gratuit"], "c": []}:
            pb.append(f"à l'écran : mentions inattendues {r}")
        await ctx.close()

        ctx, page = await page_neuve(nav)
        for n, modele in enumerate(choisir()):
            metier = metiers.get(modele, "autre")
            liste = etat[metier]["liste"]
            choix = [liste[0], liste[-1]]
            intrus = "Attestation Consuel" if metier != "electricien" else "Sans silicone"
            for cas, valeur, attendu in (("aucune", {"l": [], "a": ""}, []), ("choisies", {"l": choix + [intrus], "a": "Mention libre <b>zwouic</b>"}, choix + ["Mention libre zwouic"])):
                d = dossier(n, modele, metier, [], False)
                d["id"], d["champs"]["af-mentions"] = f"{cas}{n}", json.dumps(valeur, ensure_ascii=False)
                r = await demander(page, d)
                faits += 1
                if not r.get("ok"):
                    pb.append(f"[{modele}] {cas} : refusé : " + "; ".join(r.get("problemes") or [])[:200])
                    continue
                site = r["html"]
                vues = [x for x in affichees(site) if not SOIN.search(x) and not re.search("ADELI|RPPS", x)]
                texte = H.unescape(re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", re.sub(r"<(script|style)[\s\S]*?</\1>", "", site))))
                if modele.endswith(".html"):
                    if sorted(vues) != sorted(attendu):
                        pb.append(f"[{modele}] {cas} : attendu {attendu}, vu {vues}")
                elif any(x not in texte for x in attendu):
                    pb.append(f"[{modele}] {cas} : une mention choisie manque")
                if intrus in texte:
                    pb.append(f"[{modele}] {cas} : mention d'un autre métier « {intrus} »")
                if "data-hood-etiquette" in site or "data-hood-masque" in site:
                    pb.append(f"[{modele}] {cas} : un repère interne est resté")
                if cas == "aucune" and re.search(r"gratuit", texte, re.I):
                    pb.append(f"[{modele}] « gratuit » affirmé sans l'accord du client : " + re.search(r".{0,40}gratuit.{0,20}", texte, re.I).group(0))
        await nav.close()
    for x in pb:
        print("ECHEC " + x)
    print(f"== mentions au choix : {len(etat)} métiers, {faits} sites, " + ("OK" if not pb else f"{len(pb)} échec(s)"))
    sys.exit(1 if pb or not faits else 0)


asyncio.run(main())
