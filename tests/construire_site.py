"""HOO-257 : le script outils/construire_site.py construit le site d'un client sans personne devant l'écran.

Avec des réponses fictives (un fleuriste, un plombier) :
1. le script refuse (code 2), n'écrit aucun fichier, et le seul problème rendu est la case
   « mentions légales » à compléter (point non tranché, HOO-257) : tout le reste du site passe le contrôle ;
2. des réponses sans métier sont refusées (code 1), sans fichier.
Aucune donnée n'est envoyée : le script coupe Supabase et Turnstile et sert le site en local.

Lancer :  python3 tests/construire_site.py      Variable : CHROME (facultatif).
"""
import json
import os
import subprocess
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(RACINE, "outils", "construire_site.py")
CAS = [
    ("fleuriste", {"champs": {"_metier": "fleuriste", "m-fleuriste": True, "_modele": "V01A-fleuriste.html",
                              "nom": "Fleurs Essai", "ville": "Rouen", "adresse": "12 rue Jeanne d'Arc",
                              "s1": "Bouquets du jour", "s2": "Mariages", "s3": "Deuil", "s4": "Plantes vertes"}}),
    ("plombier", {"reponses": {"champs": {"m-plombier": True, "_metier": "plombier", "nom": "Plomberie Essai",
                                          "ville": "Lyon", "s1": "Débouchage de canalisation"}}}),
]


def lancer(dossier, nom, reponses):
    entree, sortie = os.path.join(dossier, nom + ".json"), os.path.join(dossier, nom + ".html")
    with open(entree, "w", encoding="utf-8") as f:
        json.dump(reponses, f, ensure_ascii=False)
    r = subprocess.run([sys.executable, SCRIPT, entree, sortie], capture_output=True, text=True, timeout=180)
    try:
        res = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        res = {"ok": None, "problemes": [r.stdout[-300:] + r.stderr[-300:]]}
    print(f"[{nom}] code {r.returncode} : {json.dumps(res, ensure_ascii=False)[:300]}")
    return r.returncode, res, os.path.exists(sortie)


def main():
    pb = []
    with tempfile.TemporaryDirectory() as dossier:
        for nom, reponses in CAS:
            code, res, fichier = lancer(dossier, nom, reponses)
            if code != 2 or res.get("ok") is not False:
                pb.append(f"[{nom}] le site n'est pas refusé alors que les mentions légales restent à compléter")
            if fichier:
                pb.append(f"[{nom}] un fichier a été écrit malgré le refus")
            if not res.get("modele", "").endswith(".html"):
                pb.append(f"[{nom}] le modèle utilisé n'est pas indiqué")
            autres = [x for x in res.get("problemes", []) if "mentions légales" not in x]
            if autres or not res.get("problemes"):
                pb.append(f"[{nom}] problèmes autres que les mentions légales : {autres or 'aucun problème rendu'}")
        code, res, fichier = lancer(dossier, "sans-metier", {"champs": {"nom": "Sans métier"}})
        if code != 1 or fichier:
            pb.append("des réponses sans métier ne sont pas refusées avec le code 1")
    for x in pb:
        print("ECHEC " + x)
    print("== " + ("OK" if not pb else f"{len(pb)} échec(s)"))
    sys.exit(1 if pb else 0)


main()
