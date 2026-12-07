"""HOO-237 : le repère du logo (« lg » dans la liste des modèles de maquette.html) ne doit pas
se trouver aussi dans le menu du haut. Sinon, l'aperçu et le fichier livré prennent le menu
pour le logo : le menu est remplacé par le nom du client et le nom d'exemple reste en logo.

Sans navigateur, une seconde. Lancer depuis la racine du dépôt : python tests/logo_modeles.py
"""
import os
import re
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
maquette = open(os.path.join(RACINE, "maquette.html"), encoding="utf-8").read()

entrees = re.findall(r'\{"f": "([^"]+\.html)"[^{}]*?"lg": "([^"]*)"', maquette)
if not entrees:
    sys.exit("ÉCHEC : aucune entrée « lg » trouvée dans maquette.html (format de la liste changé ?)")

erreurs, vus = [], 0
for fichier, lg in entrees:
    chemin = os.path.join(RACINE, "modeles", fichier)
    if not lg.strip() or not os.path.exists(chemin):
        continue
    html = open(chemin, encoding="utf-8").read()
    entete = re.search(r"<header.*?</header>", html, re.S)
    if not entete:
        continue
    vus += 1
    menu = " ".join(re.findall(r"<nav.*?</nav>", entete.group(0), re.S))
    texte_menu = re.sub(r"<[^>]+>", " ", menu)
    if lg in texte_menu:
        erreurs.append(f"{fichier} : le repère du logo « {lg} » est aussi dans le menu")

if erreurs:
    print("\n".join(erreurs))
    sys.exit(f"ÉCHEC : {len(erreurs)} modèle(s) sur {vus}")
print(f"OK : {vus} modèles, aucun repère de logo dans le menu")
