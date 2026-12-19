#!/usr/bin/env python3
"""Construit la copie de test du site, pour staging.hood-web.com (HOO-166, 8 déc. 2026).

Commande de construction de Cloudflare Pages (projet hood-web-staging) :
    python3 scripts/construire_staging.py
Dossier de sortie : _staging

hood-web.com (GitHub Pages, fichiers du dépôt) ne change pas : seule la copie
dans _staging est modifiée. Dans la copie :
  1. compte.js parle à la base de test hood-test, pas à la production, et sans captcha ;
  2. PAIEMENT_REEL passe à false (maquette.html, merci.html) : la page dit « essai » ;
  3. chaque page porte « noindex » et un bandeau « SITE DE TEST » ; robots.txt
     interdit tout, un en-tête X-Robots-Tag aussi (fichier _headers de Cloudflare) ;
  4. ni CNAME (domaine de la production) ni sitemap.xml.
Si une ligne attendue a changé dans le site, le script s'arrête en erreur : la copie
n'est pas publiée, plutôt qu'une copie branchée sur la production.
La clé « sb_publishable_… » de hood-test est une clé publique, faite pour être dans une page.
"""
import pathlib
import re
import shutil
import sys

RACINE = pathlib.Path(__file__).resolve().parent.parent
SORTIE = RACINE / "_staging"
EXCLUS = {".git", ".github", "tests", "scripts", "_staging", "CNAME", "sitemap.xml", "node_modules"}

PROD = "https://zkufkvquoityqhucgshb.supabase.co"
TEST_URL = "https://hmtznyycbcujwmsllksk.supabase.co"
TEST_CLE = "sb_publishable_jkkgF4yfVA93hbOy4GCHoA_gILqRm-B"

META = '<meta name="robots" content="noindex, nofollow">'
BANDEAU = ('<div id="hood-staging" style="position:fixed;left:0;right:0;bottom:0;z-index:2147483647;'
           'background:#b00020;color:#fff;font:600 13px/1.4 system-ui,sans-serif;text-align:center;'
           'padding:6px 8px;pointer-events:none">SITE DE TEST · base hood-test, Stripe en test · '
           'rien n\'est débité, rien n\'est envoyé</div>')


def erreur(msg: str) -> None:
    print("ERREUR construction staging : " + msg, file=sys.stderr)
    sys.exit(1)


def remplacer(chemin: pathlib.Path, motif: str, par: str, nb: int | None = 1) -> None:
    texte = chemin.read_text(encoding="utf-8")
    trouve = len(re.findall(motif, texte))
    if trouve == 0 or (nb is not None and trouve != nb):
        erreur(f"{chemin.name} : {trouve} occurrence(s) de {motif!r} au lieu de {nb or 'au moins 1'}")
    chemin.write_text(re.sub(motif, par, texte), encoding="utf-8")


def construire() -> None:
    if SORTIE.exists():
        shutil.rmtree(SORTIE)
    SORTIE.mkdir()
    for p in RACINE.iterdir():
        if p.name in EXCLUS:
            continue
        if p.is_dir():
            shutil.copytree(p, SORTIE / p.name)
        else:
            shutil.copy2(p, SORTIE / p.name)

    # 1. Base de test, sans captcha
    remplacer(SORTIE / "compte.js",
              r'window\.HOOD_COMPTE = \{ url: "https://zkufkvquoityqhucgshb\.supabase\.co", cle: "sb_publishable_[A-Za-z0-9_-]+", turnstile: "[A-Za-z0-9_-]+" \};',
              f'window.HOOD_COMPTE = {{ url: "{TEST_URL}", cle: "{TEST_CLE}", turnstile: "" }}; /* copie staging (HOO-166) */')

    # 2. Mode essai sur les pages de commande
    for nom in ("maquette.html", "merci.html"):
        remplacer(SORTIE / nom, r"const PAIEMENT_REEL=(true|false);", "const PAIEMENT_REEL=false;")

    # 3. noindex et bandeau sur chaque page
    for page in SORTIE.rglob("*.html"):
        texte = page.read_text(encoding="utf-8")
        texte, n = re.subn(r"<head([^>]*)>", lambda m: m.group(0) + META, texte, count=1, flags=re.I)
        if n == 0:
            texte = META + texte
        if page.parent == SORTIE:  # les modèles (iframes de l'aperçu) n'ont pas le bandeau
            texte, n = re.subn(r"<body([^>]*)>", lambda m: m.group(0) + BANDEAU, texte, count=1, flags=re.I)
            if n == 0:
                texte += BANDEAU
        page.write_text(texte, encoding="utf-8")
    (SORTIE / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    (SORTIE / "_headers").write_text("/*\n  X-Robots-Tag: noindex, nofollow\n", encoding="utf-8")

    # 4. Garde-fou final : plus aucune trace de la base de production
    for f in SORTIE.rglob("*"):
        if f.is_file() and f.suffix in {".html", ".js", ".txt", ".xml", ".json"}:
            if PROD in f.read_text(encoding="utf-8", errors="ignore"):
                erreur(f"la base de production est encore citée dans {f.relative_to(SORTIE)}")
    print(f"Copie staging prête dans {SORTIE.name}/ (base hood-test, noindex, mode essai).")


if __name__ == "__main__":
    construire()
