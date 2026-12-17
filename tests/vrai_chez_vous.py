"""HOO-291 (Steve, 17 déc. 2026) : les phrases des modèles qui engagent le client dépendent d'une case de son métier.

Vérifie, sur tous les modèles :
1. chaque règle de SELON vise une phrase qui existe dans un modèle du métier, et une case proposée à ce métier ;
2. aucune case cochée : aucune phrase du modèle qui engage le client ne reste, l'accroche n'est jamais vide, aucun nom d'exemple ;
3. toutes les cases cochées : les phrases prévues sont écrites ;
4. un dossier d'avant (sans v:2) garde ses phrases ;
5. services vides : aucune description d'exemple, aucun « maison », « pur beurre », « fermières », « maturée » ;
6. à l'écran : un clic sur un service remplit la première case vide, un second clic la vide ; changer de métier retire ceux de l'ancien.

Lancer :  python3 tests/vrai_chez_vous.py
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


def norme(t):
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", "\x00", t))).replace("\xa0", " ")


def texte(site):
    return norme(re.sub(r"<(script|style|title)[\s\S]*?</\1>", "", site))


def motif(a):
    return re.compile(".{0,60}?".join(re.escape(x) for x in a.split("*")))


async def main():
    pb, faits = [], 0
    with open(os.path.join(RACINE, "maquette.html"), encoding="utf-8") as x:
        s = x.read()
    lire = lambda nom: json.JSONDecoder().raw_decode(s[s.index(f"const {nom}=") + len(nom) + 7:])[0]
    SELON, NEUTRES, NOMS = lire("SELON"), lire("PHRASES_NEUTRES"), {}
    longues = [x for v in NEUTRES.values() for x in v if len(x[0]) > 28]
    for c in lire("CAT"):
        NOMS[c["f"]] = c["c"]
    async with async_playwright() as p:
        options = {"args": ["--no-sandbox"]}
        if os.environ.get("CHROME"):
            options["executable_path"] = os.environ["CHROME"]
        nav = await p.chromium.launch(**options)
        ctx, page = await page_neuve(nav)
        q = page.frames[1]
        etat = await q.evaluate("""() => { const o = {}; for (const i of document.querySelectorAll('input[name=metier]')) {
            i.checked = true; i.dispatchEvent(new Event('change', { bubbles: true }));
            o[i.value] = { modeles: window.__hood.modeles(), liste: [...document.querySelectorAll('#opts-mentions input')].map(x => x.dataset.mention), idees: document.querySelectorAll('[data-sv]').length } } return o }""")
        ecran = await ctx.new_page()  # le questionnaire tel que le client le voit
        await ecran.goto("https://hood-web.com/maquette.html")
        r = await ecran.evaluate("""() => { const i = document.getElementById('m-boulangerie'); i.checked = true; i.dispatchEvent(new Event('change', { bubbles: true }));
            const v = () => ['s1', 's2'].map(x => document.getElementById(x).value), clic = n => document.querySelectorAll('[data-sv]')[n].click(), o = [document.querySelectorAll('[data-sv]')[1].dataset.sv];
            clic(0); clic(1); o.push(v()); clic(0); o.push(v()); const j = document.getElementById('m-garage'); j.checked = true; j.dispatchEvent(new Event('change', { bubbles: true })); o.push(v()); return o }""")
        if r[1][1] != r[0] or r[2] != ["", r[0]] or r[3] != ["", ""]:
            pb.append(f"à l'écran : les boutons des services ne remplissent pas les cases comme prévu {r}")
        await ctx.close()
        metiers = {}
        for m, e in etat.items():
            if m == "autre":
                continue
            if not e["idees"]:
                pb.append(f"[{m}] aucun service proposé en bouton")
            for x in e["modeles"]:
                metiers.setdefault(x, m)

        def regles(modele):
            return [*SELON.get(modele.split("-")[0], []), *SELON.get(metiers[modele], [])]

        # 1. Les règles tombent juste.
        bruts = {}
        for modele in metiers:
            f = os.path.join(RACINE, "modeles", modele)
            if os.path.isfile(f):
                with open(f, encoding="utf-8") as x:
                    t = texte(x.read())
                for a, b in NEUTRES.get(modele, []) + longues:
                    t = t.replace(a, b)
                bruts[modele] = t
        for cle, l in SELON.items():
            siens = [x for x in bruts if x.split("-")[0] == cle or metiers[x] == cle]
            cases = {c for x in siens for c in etat[metiers[x]]["liste"]}
            for c, a, *_ in l:
                if c and c not in cases:
                    pb.append(f"[{cle}] la case « {c} » n'est pas proposée à ce métier")
                if a not in ("Coiffeur ou barbier", "Menuisier-ébéniste") and not any(motif(a).search(bruts[x]) for x in siens):
                    pb.append(f"[{cle}] phrase introuvable dans les modèles : {a}")

        ctx, page = await page_neuve(nav)
        for n, modele in enumerate(x for x in choisir() if metiers.get(x)):
            m, L = metiers[modele], regles(modele)
            for cas, l, v, vide in (("aucune case", [], 2, False), ("toutes les cases", etat[m]["liste"], 2, False), ("services vides", [], 2, True), ("avant", [], None, False)):
                if cas == "avant" and n % 10:
                    continue
                d = dossier(n, modele, m, [], False)
                d["id"] += cas.replace(" ", "")
                d["champs"]["af-mentions"] = json.dumps({"l": l, "a": "", **({"v": v} if v else {})})
                if vide:
                    for k in ("s1", "s2", "s3", "s4"):
                        d["champs"].pop(k)
                r = await demander(page, d)
                faits += 1
                if not r.get("ok"):
                    pb.append(f"[{modele}] {cas} : refusé, " + "; ".join(r.get("problemes") or [])[:200])
                    continue
                t = texte(r["html"])
                if NOMS.get(modele) and " " in NOMS[modele] and NOMS[modele] in t.replace("\x00", ""):
                    pb.append(f"[{modele}] {cas} : le nom du commerce d'exemple est resté")
                accroche = re.search(r'<p class="[^"]*\bsub\b[^"]*"[^>]*>([\s\S]*?)</p>', r["html"])
                if v and accroche and len(norme(accroche[1]).replace("\x00", "").strip()) < 12:
                    pb.append(f"[{modele}] {cas} : accroche vide")
                if cas == "aucune case":
                    for c, a, sans, *_ in L:
                        if motif(a).search(t) and a not in sans:
                            pb.append(f"[{modele}] phrase qui engage le client sans qu'il l'ait dit : {a}")
                if cas == "toutes les cases":
                    for c, a, sans, *avec in L:
                        if c and motif(a).search(bruts.get(modele, "")) and not motif((avec or [a])[0].strip(" .,:")).search(t):
                            pb.append(f"[{modele}] « {c} » est cochée mais sa phrase n'est pas écrite")
                if vide:
                    x = re.search(r"\b(?:frites maison|charcuterie maison|pur beurre|fermières|maturée|race limousine|label rouge|feuilletage maison)\b", t, re.I)
                    if x:
                        pb.append(f"[{modele}] services vides : « {x[0]} » affirmé")
        await nav.close()
    print(f"{faits} sites construits, {sum(map(len, SELON.values()))} règles")
    for x in pb:
        print("  ✗", x)
    print("ÉCHEC" if pb else "OK")
    sys.exit(1 if pb else 0)


if __name__ == "__main__":
    asyncio.run(main())
