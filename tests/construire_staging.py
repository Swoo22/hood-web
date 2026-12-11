"""HOO-166 : la copie de test (staging) parle à hood-test, en mode essai, non indexée ;
les fichiers du site (hood-web.com) ne changent pas. Sans réseau ni navigateur."""
import hashlib
import pathlib
import shutil
import subprocess
import sys

R = pathlib.Path(__file__).resolve().parent.parent
S = R / "_staging"


def empreinte(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


avant = {n: empreinte(R / n) for n in ("compte.js", "maquette.html", "merci.html", "index.html", "robots.txt", "CNAME")}
subprocess.run([sys.executable, str(R / "scripts" / "construire_staging.py")], check=True)
try:
    ok = []
    def verifier(c, m):
        if not c:
            raise SystemExit("ÉCHEC : " + m)
        ok.append(m)

    verifier(all(empreinte(R / n) == h for n, h in avant.items()), "les fichiers de hood-web.com ne changent pas")
    compte = (S / "compte.js").read_text(encoding="utf-8")
    verifier("hmtznyycbcujwmsllksk.supabase.co" in compte and "zkufkvquoityqhucgshb" not in compte, "compte.js : base hood-test")
    verifier('turnstile: ""' in compte, "compte.js : sans captcha")
    for n in ("maquette.html", "merci.html"):
        t = (S / n).read_text(encoding="utf-8")
        verifier("const PAIEMENT_REEL=false;" in t and "PAIEMENT_REEL=true" not in t, n + " : mode essai")
    idx = (S / "index.html").read_text(encoding="utf-8")
    verifier('content="noindex, nofollow"' in idx and "SITE DE TEST" in idx, "index.html : noindex et bandeau")
    modele = next((S / "modeles").glob("*.html")).read_text(encoding="utf-8")
    verifier('content="noindex, nofollow"' in modele and "SITE DE TEST" not in modele, "modèles : noindex, sans bandeau")
    verifier((S / "robots.txt").read_text() == "User-agent: *\nDisallow: /\n", "robots.txt interdit tout")
    verifier("X-Robots-Tag: noindex" in (S / "_headers").read_text(), "en-tête X-Robots-Tag")
    verifier(not (S / "CNAME").exists() and not (S / "sitemap.xml").exists() and not (S / ".git").exists(), "ni CNAME, ni sitemap, ni .git")
    print(f"construire_staging : {len(ok)} vérifications réussies")
finally:
    shutil.rmtree(S, ignore_errors=True)
