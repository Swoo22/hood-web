"""HOO-254 : dans l'espace client, chaque facture s'affiche dans sa monnaie.

Depuis le 8 déc. 2026, un client étranger peut payer dans sa monnaie (conversion de Stripe).
La base (PR Swoo22/Hood « factures, la monnaie de Stripe est gardée ») renvoie la monnaie de chaque facture.
On vérifie la fonction d'affichage d'espace.html, dans Chromium :
- monnaie absente (base d'avant la PR Hood) : euros, comme avant ;
- « eur », « usd », « GBP » : le montant dans cette monnaie ;
- monnaie inconnue (null) ou illisible : aucun montant (le lien « Voir la facture » reste) ;
- jamais « € » derrière un montant qui n'est pas en euros.
Aucun réseau, aucune donnée : la fonction est lue dans le fichier et essayée seule.

Lancer :  python3 tests/espace_monnaie.py
"""
import asyncio
import pathlib
import re
import sys

from playwright.async_api import async_playwright

SOURCE = (pathlib.Path(__file__).resolve().parent.parent / "espace.html").read_text(encoding="utf-8")
M = re.search(r"const montant=(\(c,m\)=>\{.*?catch\(e\)\{return \"\";\}\});", SOURCE, re.S)

CAS = [
    ("monnaie absente : euros comme avant", 29000, "ABSENTE", "€", True),
    ("euros", 29000, "eur", "€", True),
    ("dollars", 31500, "usd", "$", False),
    ("livres, code en majuscules", 1100, "GBP", "£", False),
    ("monnaie inconnue", 1000, None, "", None),
    ("monnaie illisible", 1000, "euro", "", None),
    ("montant absent", None, "eur", "", None),
]


async def main() -> int:
    if not M:
        print("ECHEC : fonction « montant » introuvable dans espace.html")
        return 1
    echecs = 0
    async with async_playwright() as p:
        nav = await p.chromium.launch()
        page = await nav.new_page()
        await page.set_content("<!doctype html><title>essai</title>")
        for nom, c, m, signe, euros in CAS:
            texte = await page.evaluate(
                "([f, c, m]) => (0, eval)('(' + f + ')')(c, m === 'ABSENTE' ? undefined : m)", [M.group(1), c, m])
            ok = (signe in texte) if signe else texte == ""
            if euros is False:
                ok = ok and "€" not in texte
            print(("OK   " if ok else "ECHEC"), nom, "->", repr(texte))
            echecs += 0 if ok else 1
        await nav.close()
    print(f"{len(CAS) - echecs}/{len(CAS)} vérifications réussies")
    return 1 if echecs else 0


sys.exit(asyncio.run(main()))
