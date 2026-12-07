"""HOO-168 : modeles/catalogue.json doit décrire les vrais modèles.

Pour chaque modèle de modeles/ :
- il a une entrée dans catalogue.json, et chaque entrée a son fichier ;
- « couleurs » = ses vraies couleurs, dans cet ordre : fond (cream), papier (paper), texte (ink),
  texte secondaire (muted), couleur principale (green), accent (accent). Un modèle déclare ses couleurs
  deux fois (base commune, puis les siennes) : c'est la dernière valeur qui compte, comme dans le navigateur ;
- la ville de « cp_ville » (sinon « lieu ») est complète (pas « 72000 Le ») et figure telle quelle dans le modèle.

Lancer :  python3 tests/catalogue_modeles.py            (vérifie, sort en erreur si un écart)
          python3 tests/catalogue_modeles.py --corriger (réécrit les couleurs du catalogue d'après les modèles)
Aucun navigateur ni réseau.
"""
import json
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
DOSSIER = os.path.join(ICI, "..", "modeles")
CATALOGUE = os.path.join(DOSSIER, "catalogue.json")
ORDRE = ["cream", "paper", "ink", "muted", "green", "accent"]
TRONQUE = re.compile(r"\s(?:Le|La|Les|L'|L’|Saint|Sainte|Saint-|Sur|Sous|En)\s*$")


def couleurs(chemin):
    s = open(chemin, encoding="utf-8").read()
    s = re.sub(r"url\(data:[^)]*\)", "", s)
    v = {}
    for bloc in re.findall(r":root\s*\{([^}]*)\}", s):
        for nom, val in re.findall(r"--([\w-]+)\s*:\s*([^;]+);", bloc):
            v[nom] = val.strip()
    manque = [n for n in ORDRE if not re.fullmatch(r"#[0-9A-Fa-f]{6}", v.get(n, ""))]
    return [v[n].upper() for n in ORDRE] if not manque else None, manque, s


def main():
    corriger = "--corriger" in sys.argv
    cat = json.load(open(CATALOGUE, encoding="utf-8"))
    fichiers = sorted(f for f in os.listdir(DOSSIER) if f.endswith(".html"))
    pb = []
    noms = [e["fichier"] for e in cat]
    for f in fichiers:
        if f not in noms:
            pb.append(f"{f} : absent de catalogue.json")
    for e in cat:
        chemin = os.path.join(DOSSIER, e["fichier"])
        if not os.path.exists(chemin):
            pb.append(f"{e['fichier']} : dans catalogue.json mais le fichier n'existe pas")
            continue
        vraies, manque, texte = couleurs(chemin)
        if vraies is None:
            pb.append(f"{e['fichier']} : couleurs introuvables dans le modèle ({', '.join(manque)})")
        elif e.get("couleurs") != vraies:
            if corriger:
                e["couleurs"] = vraies
            else:
                pb.append(f"{e['fichier']} : couleurs du catalogue {e.get('couleurs')} au lieu de {vraies}")
        # Les modèles d'artisans sans adresse (plombier, électricien, chauffagiste) n'ont que « lieu »
        champ = "cp_ville" if e.get("cp_ville") else "lieu"
        ville = re.sub(r"^\d{5}\s*", "", e.get(champ) or "").strip()
        if not ville or len(ville) < 2 or TRONQUE.search(" " + ville):
            pb.append(f"{e['fichier']} : ville tronquée ou vide dans {champ} : {e.get(champ)!r}")
        elif ville not in texte:
            pb.append(f"{e['fichier']} : la ville {ville!r} de {champ} n'est pas dans le modèle")
    if corriger:
        with open(CATALOGUE, "w", encoding="utf-8") as out:
            json.dump(cat, out, ensure_ascii=False, indent=1)
            out.write("\n")
    distinctes = len({tuple(e.get("couleurs") or []) for e in cat})
    print(f"{len(cat)} modèles au catalogue, {len(fichiers)} fichiers, {distinctes} palettes différentes")
    for x in pb:
        print("ECHEC " + x)
    print("== " + ("OK" if not pb else f"{len(pb)} échec(s)"))
    sys.exit(1 if pb else 0)


main()
