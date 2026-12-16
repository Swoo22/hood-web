/* Mesure d'audience, cookies et tests utilisateurs (HOO-216, 30 Nov. 2026 ; tests : 25 Nov. 2026).
   PostHog, serveurs en Europe (Francfort). Trois cas, sur hood-web.com uniquement :
   1. Testeur prévenu, arrivé par un lien hood-web.com/maquette?test=1&testeur=T03 :
      visite enregistrée (souris, clics, défilement, étapes), comme avant. Pas de bandeau :
      le testeur a accepté le test. Gardé 7 jours ; ?test=0 l'arrête.
   2. Visiteur qui clique « Accepter » : même enregistrement, avec un cookie PostHog.
   3. Visiteur qui n'a pas encore choisi : comptage des pages vues SANS cookie, sans
      identifiant gardé dans le navigateur et sans enregistrement de la visite.
      Visiteur qui clique « Refuser » : rien du tout, aucun appel à PostHog.
   - Le choix est gardé 6 mois (clé « hood_cookies »), puis le bandeau revient.
     « Gérer mes cookies » (bas de page, page /cookies) rouvre le bandeau à tout moment.
   - Tous les champs de saisie sont masqués (on voit qu'on tape, jamais ce qu'on tape),
     ainsi que les textes qui affichent l'email, l'entreprise titulaire ou le compte.
   - L'aperçu du futur site n'est jamais enregistré (cadre vide), et l'outil de livraison
     (/maquette?livrer=1) n'est jamais enregistré du tout (HOO-222, 1er déc. 2026).
   - Hors hood-web.com (copie locale, tests automatiques, autre domaine) : rien n'est chargé.
   - La clé PostHog « phc_… » est une clé publique de navigateur, faite pour être visible.
   Utilisation dans les pages : window.HOOD_SUIVI("nom_evenement", {propriétés}). */
(function () {
  "use strict";
  var CLE = "phc_uGaP6jghmPfqUbtLoU5PZB7LjHYYm55fXsw7tk3Rm5Le";
  var HOTE = "https://eu.i.posthog.com";
  var SCRIPT = "https://eu-assets.i.posthog.com/static/array.full.js";
  var SITE = /^(www\.)?hood-web\.com$/.test(location.hostname);
  var MEMO = "hood_test", DUREE = 7 * 24 * 3600 * 1000;
  var CHOIX = "hood_cookies", SIX_MOIS = 182 * 24 * 3600 * 1000;
  /* HOO-222 : + adresses proposées à partir du nom de l'entreprise (#dom-sugg, #dom-chips, #dom-etat, #ok-dom) */
  /* HOO-222, 7 déc. : + exemples de ton (« Bienvenue chez <nom> … à <ville> »), « Le site de <nom> » et l'alerte du titulaire */
  var MASQUE = "#tit-ok,#tit-res,#tit-contact,#bonjour,#factures,#dom-sugg,#dom-chips,#dom-etat,#ok-dom,#ready-lead,#tit-alerte,[id^='af-ex-'],[data-masque]";
  /* HOO-222 : l'aperçu du futur site (#browser : barre d'adresse et iframe#frame) montre le nom, le téléphone, l'adresse et
     les textes du client. Il est exclu de l'enregistrement : PostHog n'en garde qu'un cadre vide. */
  var BLOQUE = "#browser,#frame,.ph-no-capture,[data-bloque]";
  /* Outil de livraison (/maquette?livrer=1) : réponses réelles d'un client, jamais enregistré. */
  /* HOO-274 : pareil quand l'équipe modifie le site d'un client depuis le pilotage (&equipe=1). */
  var LIVRER = /[?&](livrer|equipe)(=|&|$)/.test(location.search);
  var file = [];
  window.HOOD_SUIVI = function (nom, props) { file.push([nom, props || {}]); };

  function lireLS(k) { try { var v = JSON.parse(localStorage.getItem(k) || "null"); return v && v.fin > Date.now() ? v : null; } catch (e) { return null; } }
  function ecrireLS(k, v) { try { v ? localStorage.setItem(k, JSON.stringify(v)) : localStorage.removeItem(k); } catch (e) {} }

  /* Efface ce que PostHog a pu laisser (cookie ph_…, stockage ph_… / __ph…) */
  function effacerPostHog() {
    try {
      document.cookie.split(";").forEach(function (c) {
        var n = c.split("=")[0].trim();
        if (/^ph_|^__ph/.test(n)) ["", "; domain=." + location.hostname.replace(/^www\./, ""), "; domain=" + location.hostname].forEach(function (d) {
          document.cookie = n + "=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/" + d;
        });
      });
      [localStorage, sessionStorage].forEach(function (st) {
        for (var i = st.length - 1; i >= 0; i--) { var k = st.key(i); if (/^ph_|^__ph/.test(k)) st.removeItem(k); }
      });
    } catch (e) {}
  }

  var q = new URLSearchParams(location.search);
  if (q.get("test") === "0") { ecrireLS(MEMO, null); }
  else if (q.get("test") === "1") {
    var code = (q.get("testeur") || "").toUpperCase();
    ecrireLS(MEMO, { testeur: /^T\d{1,3}$/.test(code) ? code : "T00", fin: Date.now() + DUREE });
  }
  var testeur = lireLS(MEMO);
  var choix = lireLS(CHOIX);

  /* Lien « Gérer mes cookies » : dans le bas de page s'il existe, sinon discret en fin de page */
  function lienGerer() {
    if (!SITE || testeur || document.getElementById("hood-gerer-cookies")) return;
    var a = document.createElement("a");
    a.id = "hood-gerer-cookies"; a.href = "#"; a.textContent = "Gérer mes cookies";
    a.addEventListener("click", function (e) { e.preventDefault(); bandeau(); });
    var bas = document.querySelector(".footer-bottom");
    if (bas) { var ref = bas.querySelector('a[href="/mentions-legales"]'); ref ? ref.insertAdjacentElement("afterend", a) : bas.appendChild(a); }
    else { a.style.cssText = "display:block;text-align:center;font:13px/1.4 Inter,Arial,sans-serif;color:#555;padding:16px 0 24px"; document.body.appendChild(a); }
  }

  /* Bandeau : « Refuser » et « Accepter » de même taille et même poids */
  function bandeau() {
    if (document.getElementById("hood-cookies")) return;
    var d = document.createElement("div");
    d.id = "hood-cookies"; d.setAttribute("role", "dialog"); d.setAttribute("aria-label", "Cookies");
    d.style.cssText = "position:fixed;left:16px;right:16px;bottom:16px;z-index:2147483000;max-width:560px;margin:0 auto;background:#fff;color:#111;border:1px solid #ddd;border-radius:12px;box-shadow:0 10px 30px rgba(0,0,0,.15);padding:18px 20px;font:15px/1.5 Inter,Arial,sans-serif";
    d.innerHTML = '<p style="margin:0 0 14px">Nous comptons les visites sans cookie. Si vous acceptez, nous enregistrons aussi votre navigation (souris, clics, défilement ; jamais ce que vous tapez) pour améliorer le site. <a href="/cookies" style="color:inherit;text-decoration:underline">En savoir plus</a></p>'
      + '<div style="display:flex;gap:10px"><button type="button" data-c="non">Refuser</button><button type="button" data-c="oui">Accepter</button></div>';
    Array.prototype.forEach.call(d.querySelectorAll("button"), function (b) {
      b.style.cssText = "flex:1;padding:11px 0;font:600 15px Inter,Arial,sans-serif;border:2px solid #111;border-radius:8px;background:#111;color:#fff;cursor:pointer";
      b.addEventListener("click", function () { choisir(b.getAttribute("data-c")); });
    });
    document.body.appendChild(d);
  }

  function choisir(c) {
    var avant = choix && choix.c;
    ecrireLS(CHOIX, { c: c, fin: Date.now() + SIX_MOIS });
    var d = document.getElementById("hood-cookies"); if (d) d.remove();
    if (c === avant) return;
    if (c === "non") {
      try { if (window.posthog && window.posthog.opt_out_capturing) window.posthog.opt_out_capturing(); } catch (e) {}
      effacerPostHog();
    }
    location.reload(); /* repart proprement avec le nouveau réglage */
  }
  window.HOOD_COOKIES = bandeau;

  function brancher(p, mode) {
    p.register({ mode: mode });
    window.HOOD_SUIVI = function (nom, props) { p.capture(nom, props || {}); };
    file.forEach(function (e) { p.capture(e[0], e[1]); }); file = [];
    /* Messages d'erreur affichés (textes du site, jamais les saisies) */
    var err = document.getElementById("err");
    if (err && window.MutationObserver) new MutationObserver(function () {
      var m = (err.textContent || "").trim(); if (m) p.capture("message_erreur", { message: m.slice(0, 200) });
    }).observe(err, { childList: true, characterData: true, subtree: true });
  }

  function demarrer() {
    lienGerer();
    if (!SITE || !CLE || LIVRER) { window.HOOD_SUIVI = function () {}; return; }
    var mode = testeur ? "test" : choix && choix.c === "oui" ? "consenti" : choix && choix.c === "non" ? "refus" : "anonyme";
    if (mode === "anonyme") bandeau();
    if (mode === "refus") { window.HOOD_SUIVI = function () {}; effacerPostHog(); return; }

    var commun = {
      api_host: HOTE,
      ui_host: "https://eu.posthog.com",
      /* l'identifiant de paiement Stripe n'est pas envoyé (retour sur /merci) */
      sanitize_properties: function (pr) { ["$current_url", "$referrer"].forEach(function (k) { if (typeof pr[k] === "string") pr[k] = pr[k].replace(/session_id=[^&#]+/, "session_id=…"); }); return pr; },
      mask_all_element_attributes: true
    };
    var reglages;
    if (mode === "anonyme") {
      reglages = {
        cookieless_mode: "always", person_profiles: "never", autocapture: false, capture_pageview: true,
        capture_pageleave: false, disable_session_recording: true, disable_surveys: true,
        capture_dead_clicks: false, capture_heatmaps: false, enable_heatmaps: false,
        advanced_disable_feature_flags: true,
        loaded: function (p) { brancher(p, "visiteur"); }
      };
    } else {
      reglages = {
        person_profiles: "identified_only", autocapture: true, capture_pageview: true, capture_pageleave: true,
        disable_session_recording: LIVRER,
        session_recording: { maskAllInputs: true, maskTextSelector: MASQUE, blockSelector: BLOQUE },
        loaded: function (p) {
          if (testeur) { p.identify(testeur.testeur); p.register({ testeur: testeur.testeur }); brancher(p, "test_utilisateur"); }
          else brancher(p, "visiteur_consenti");
        }
      };
    }
    for (var k in commun) reglages[k] = commun[k];

    var s = document.createElement("script");
    s.async = true; s.crossOrigin = "anonymous"; s.src = SCRIPT;
    s.onload = function () { var ph = window.posthog; if (ph && ph.init) ph.init(CLE, reglages); };
    document.head.appendChild(s);
  }

  if (document.body) demarrer(); else document.addEventListener("DOMContentLoaded", demarrer);
})();
