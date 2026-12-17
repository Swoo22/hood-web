"""Modèles v2 : applique le système de mise en page HOOD (outils/ds/base.css) et les jetons d'un thème
(outils/ds/themes.json) au contenu d'un modèle existant, sans toucher à son balisage utile à l'outil de construction.

    python3 outils/ds/construire.py [modèle …]   → modeles-v2/<modèle>.html
"""
import base64, json, os, re, sys

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(os.path.dirname(ICI))
SORTIE = os.path.join(RACINE, "modeles-v2")


def police(famille, graisse, italique=False):
    nom = famille.lower().replace(" ", "-") + f"-latin-{graisse}-{'italic' if italique else 'normal'}.woff2"
    with open(os.path.join(ICI, "polices", nom), "rb") as f:
        b64 = base64.b64encode(f.read()).decode()
    return (f"@font-face{{font-family:'{famille}';font-weight:{graisse};font-style:{'italic' if italique else 'normal'};"
            f"font-display:swap;src:url(data:font/woff2;base64,{b64}) format('woff2')}}")


def construire(cle, theme):
    src = open(os.path.join(RACINE, "modeles", cle + ".html"), encoding="utf-8").read()
    tete = src[:src.index("<style>")]
    corps = src[src.index("<body"):]
    corps = corps[corps.index(">") + 1:]
    variantes = theme["variante"].split()

    # Accueil : la variante décide du voile et de la place de la photo.
    m = re.search(r'<section class="hero[^"]*">(.*?)<div class="in">', corps, re.S)
    ph = re.search(r'<div class="ph img[^"]*"([^>]*)></div>', m.group(1)).group(1)
    accueil = f'<section class="hero"><div class="ph img"{ph}></div>' + ('<div class="shade"></div>' if "photo" in variantes else "") + "\n  "
    corps = corps[:m.start()] + accueil + corps[m.end() - len('<div class="in">'):]
    # Styles posés à la main dans le contenu : le système s'en charge.
    corps = re.sub(r'(<div class="(?:lbl|head)") style="[^"]*"', r"\1", corps)
    # Flèches collées aux liens : le soulignement suffit.
    corps = re.sub(r"\s*→\s*(?=</a>)", "", corps)

    if theme.get("polices") == "modele":
        # Polices du modèle d'origine, déjà embarquées dans le fichier.
        fontes = "".join(re.findall(r"@font-face\{[^}]*\}", src))
    else:
        fontes = "".join(police(f, g) for f, gs in theme["polices"].items() for g in gs)
        fontes += "".join(police(f, g, True) for f, gs in theme.get("italiques", {}).items() for g in gs)
    jetons = ":root{" + ";".join(f"{k}:{v}" for k, v in theme["jetons"].items()) + "}"
    css = open(os.path.join(ICI, "base.css"), encoding="utf-8").read()
    classes = " ".join("v-" + v for v in variantes)
    html = f"{tete}<style>{fontes}\n{css}\n{jetons}</style>\n</head>\n<body class=\"{classes}\">{corps}"
    html = html.replace("</head>\n</head>", "</head>")
    os.makedirs(SORTIE, exist_ok=True)
    with open(os.path.join(SORTIE, cle + ".html"), "w", encoding="utf-8") as f:
        f.write(html)
    return len(html)


def themes():
    """Thème lu sur le modèle d'origine (themes-auto.json), retouché à la main dans themes.json :
    un thème « complet » (avec polices) y remplace l'auto ; sinon ses jetons s'ajoutent aux jetons lus."""
    auto = json.load(open(os.path.join(ICI, "themes-auto.json"), encoding="utf-8"))
    main = json.load(open(os.path.join(ICI, "themes.json"), encoding="utf-8"))
    tout = dict(auto)
    for cle, t in main.items():
        if "polices" in t:
            tout[cle] = t
        else:
            base = json.loads(json.dumps(auto[cle]))
            base["jetons"].update(t.get("jetons", {}))
            if "variante" in t:
                base["variante"] = t["variante"]
            tout[cle] = base
    return tout


if __name__ == "__main__":
    T = themes()
    for cle in sys.argv[1:] or T:
        print(cle, construire(cle, T[cle]), "octets")
