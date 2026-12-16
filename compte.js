/* Comptes clients HOOD (11 Nov. 2026, corrigé après le contrôle de Justine).
   Tant que url et cle sont vides, la fonction est éteinte : le questionnaire
   marche comme avant, sans champ email ni enregistrement.
   url       : adresse du projet Supabase HOOD (https://xxxx.supabase.co)
   cle       : clé publique « publishable » du projet (faite pour être dans une page web)
   turnstile : clé publique du captcha Cloudflare Turnstile (obligatoire avant d'allumer)
   La bibliothèque Supabase est servie par hood-web.com (dossier vendor), pas par un site tiers.
   Mise en service et retour arrière : dépôt Swoo22/Hood, docs/comptes-clients.md. */
window.HOOD_COMPTE = { url: "https://zkufkvquoityqhucgshb.supabase.co", cle: "sb_publishable_RJgC_rtNKrdofg7vZ7P1Mg_A_SNAdmz", turnstile: "0x4AAAAAAF98I59gQzcJ7-IG" };

(function () {
  const C = window.HOOD_COMPTE;
  C.actif = !!(C.url && C.cle);
  const LIB = "vendor/supabase-js-2.118.0.js";
  const CLE_JETON = "hood_jeton", CLE_EMAIL = "hood_jeton_email";
  let client = null, chargement = null;

  function script(src) {
    return new Promise((ok, ko) => {
      const s = document.createElement("script");
      s.src = src; s.async = true; s.onload = ok; s.onerror = () => ko(new Error(src));
      document.head.appendChild(s);
    });
  }
  function charger() {
    if (!C.actif) return Promise.resolve(null);
    if (client) return Promise.resolve(client);
    if (!chargement) chargement = script(LIB).then(() => {
      client = window.supabase.createClient(C.url, C.cle, {
        auth: { persistSession: true, autoRefreshToken: true, detectSessionInUrl: true, flowType: "implicit" }
      });
      return client;
    }).catch(e => { chargement = null; throw e; });
    return chargement;
  }

  /* Captcha Turnstile : un jeton neuf avant chaque envoi de lien. */
  let tsPret = null, tsBoite = null;
  function captcha() {
    if (!C.turnstile) return Promise.resolve(undefined);
    if (!tsPret) tsPret = script("https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit");
    return tsPret.then(() => new Promise((ok, ko) => {
      if (!tsBoite) { tsBoite = document.createElement("div"); tsBoite.style.cssText = "margin:12px 0"; (document.getElementById("captcha") || document.body).appendChild(tsBoite); }
      tsBoite.innerHTML = "";
      window.turnstile.render(tsBoite, {
        sitekey: C.turnstile, appearance: "interaction-only", language: "fr",
        callback: t => ok(t), "error-callback": () => ko(new Error("captcha")), "expired-callback": () => ko(new Error("captcha"))
      });
    }));
  }

  const lire = k => { try { return localStorage.getItem(k) } catch (e) { return null } };
  const ecrire = (k, v) => { try { v == null ? localStorage.removeItem(k) : localStorage.setItem(k, v) } catch (e) {} };
  const norm = e => String(e || "").trim().toLowerCase();
  C.emailValide = e => /^[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,24}$/.test(String(e || "").trim()); /* HOO-249 : plus de virgule ni de signe en fin d'adresse */
  /* 19 Nov. 2026 (diagnostic d'Aymeric : Plombier devenait Nettoyage) : chaque visite a SON projet.
     Le jeton de la visite reste en mémoire, dans cet onglet seulement (jetonVisite) : il sert à
     enregistrer, envoyer les photos et payer. Le jeton gardé dans le navigateur (localStorage) ne sert
     plus qu'à proposer « Reprendre le site commencé » ; il n'est utilisé que si le visiteur le choisit.
     Avant, un projet d'une visite précédente (ou d'un autre onglet) pouvait recevoir les réponses
     et le paiement de la visite en cours. */
  let jetonVisite = null, emailVisite = null;
  /* HOO-190 (25 Nov. 2026) : le projet de la visite est aussi gardé dans CET onglet (sessionStorage),
     pour qu'un rechargement (F5) ne le perde pas. Un autre onglet ne le voit pas. Il n'est repris que
     par C.retrouverVisite(), appelé par le questionnaire quand il recharge le parcours de l'onglet. */
  const CLE_VISITE = "hood_visite";
  const garderVisite = () => { try { jetonVisite ? sessionStorage.setItem(CLE_VISITE, JSON.stringify({ j: jetonVisite, e: emailVisite })) : sessionStorage.removeItem(CLE_VISITE) } catch (e) {} };
  C.retrouverVisite = () => { try { const v = JSON.parse(sessionStorage.getItem(CLE_VISITE) || "null"); if (!v || !v.j) return false; jetonVisite = String(v.j); emailVisite = v.e || null; return true } catch (e) { return false } };
  C.aUnProjet = email => !!jetonVisite && (email === undefined || emailVisite === norm(email));
  C.oublierJeton = () => { jetonVisite = null; emailVisite = null; garderVisite(); ecrire(CLE_JETON, null); ecrire(CLE_EMAIL, null); };
  C.oublierLocal = () => { if (lire(CLE_JETON) !== jetonVisite || !jetonVisite) { ecrire(CLE_JETON, null); ecrire(CLE_EMAIL, null); } };
  C.reprendreLocal = () => { const j = lire(CLE_JETON); if (!j) return false; jetonVisite = j; emailVisite = lire(CLE_EMAIL); garderVisite(); return true; };
  /* Adresses d'essai de l'équipe (19 Nov. 2026) : essais@hood-web.com et essais+…@hood-web.com.
     La base les reconnaît (plafonds à part, effacées au bout de 2 jours) ; aucun lien n'est envoyé par mail. */
  C.estEssai = e => /^essais(\+[^@]*)?@hood-web\.com$/i.test(String(e || "").trim());
  /* Second contrôle de Justine (17 Nov. 2026) : oublier aussi le projet du compte relu par l'espace,
     quand le visiteur a commencé un autre site entre-temps. */
  let projetConnecte = null;
  C.oublierProjet = () => { projetConnecte = null; };

  async function envoyerLien(sb, email, creer) {
    let jetonCaptcha;
    try { jetonCaptcha = await captcha(); } catch (e) { return false; }
    const r = await sb.auth.signInWithOtp({
      email, options: { shouldCreateUser: creer, emailRedirectTo: location.origin + "/espace.html", captchaToken: jetonCaptcha }
    });
    return !r.error;
  }

  /* Le visiteur donne son email : projet enregistré, puis lien magique. */
  C.commencer = async function (email, etat, etape) {
    const sb = await charger(); if (!sb) return { ok: false };
    const r = await sb.rpc("hood_projet_commencer", { p_email: email, p_reponses: etat, p_etape: etape });
    if (r.error || !r.data) return { ok: false };
    jetonVisite = r.data; emailVisite = norm(email); garderVisite();
    ecrire(CLE_JETON, r.data); ecrire(CLE_EMAIL, norm(email));
    if (C.estEssai(email)) return { ok: true, mail: false, essai: true };
    return { ok: true, mail: await envoyerLien(sb, email, true) };
  };

  /* Projet commencé plus tôt dans ce navigateur, relu par le jeton gardé (sans lien magique).
     Sert seulement à le proposer : il ne devient le projet de la visite que par C.reprendreLocal(). */
  C.lireLocal = async function () {
    const sb = await charger(); const j = lire(CLE_JETON);
    if (!sb || !j) return null;
    const r = await sb.rpc("hood_projet_lire", { p_jeton: j });
    if (r.error) return null;
    if (!r.data) { C.oublierLocal(); return null; }
    return Object.assign({ email: lire(CLE_EMAIL) }, r.data);
  };

  /* Sauvegarde d'une étape : par le compte connecté, sinon par le jeton.
     Renvoie "ok", "relier" (le projet a été rattaché à un compte : il faut
     ouvrir le lien du mail) ou "non". */
  C.enregistrer = async function (etat, etape) {
    const sb = await charger(); if (!sb) return "non";
    if (projetConnecte) {
      const r = await sb.rpc("hood_projet_enregistrer_connecte", { p_projet: projetConnecte, p_reponses: etat, p_etape: etape });
      if (!r.error && r.data) return "ok";
    }
    const j = jetonVisite;
    if (j) {
      const r = await sb.rpc("hood_projet_enregistrer", { p_jeton: j, p_reponses: etat, p_etape: etape });
      if (!r.error && r.data) return "ok";
      if (!r.error) { C.oublierJeton(); return "relier"; }
    }
    return "non";
  };

  /* Fin de l'affinage : le visiteur valide son site (statut « commande »,
     alerte à Steve). Par le compte connecté, sinon par le jeton. Rien n'est
     encaissé ici. Renvoie true si c'est enregistré. */
  C.valider = async function (etat) {
    const sb = await charger(); if (!sb) return false;
    if (projetConnecte) {
      const r = await sb.rpc("hood_projet_valider", { p_jeton: null, p_projet: projetConnecte, p_reponses: etat });
      if (!r.error && r.data) { projetConnecte = null; return true; }
    }
    const j = jetonVisite;
    if (j) {
      const r = await sb.rpc("hood_projet_valider", { p_jeton: j, p_projet: null, p_reponses: etat });
      if (!r.error && r.data) { C.oublierJeton(); return true; }
    }
    return false;
  };

  /* Paiement (étape 2, 12 Nov. 2026 ; débit au paiement depuis le 17 Nov.) : la
     fonction serveur « paiement-creer » fait vérifier le projet par la base, puis
     crée la page de paiement Stripe. Renvoie {url} ou {motif}. Motifs qui laissent le site retomber
     sur le lien d'essai : non_configure, cle_reelle_refusee, reseau, eteint. */
  C.payer = async function (etat, cgv) {
    const sb = await charger(); if (!sb) return { motif: "eteint" };
    const j = jetonVisite;
    if (!projetConnecte && !j) return { motif: "sans_projet" };  /* rien d'enregistré pour ce navigateur */
    let session = null;
    if (projetConnecte) { try { session = (await sb.auth.getSession()).data.session; } catch (e) { session = null; } }
    try {
      const r = await fetch(C.url + "/functions/v1/paiement-creer", {
        method: "POST",
        headers: { "content-type": "application/json", apikey: C.cle, authorization: "Bearer " + (session ? session.access_token : C.cle) },
        body: JSON.stringify({ jeton: projetConnecte ? null : j, projet: projetConnecte || null, reponses: etat, cgv: cgv || null })
      });
      const d = await r.json().catch(() => ({}));
      if (d && typeof d.url === "string" && /^https:\/\/checkout\.stripe\.com\//.test(d.url)) return { url: d.url };
      return { motif: String((d && d.motif) || (r.status === 404 ? "non_configure" : "reseau")) };
    } catch (e) { return { motif: "reseau" }; }
  };

  /* Photo envoyée pendant l'affinage : le dossier de dépôt du projet est
     redemandé avant chaque fichier (la base y vérifie les plafonds), puis le
     fichier part dans l'espace privé « photos-projets ». Renvoie {fichier}
     ou {motif} (plafond_projet, plafond_site, eteint, projet, reseau). Rien n'est lisible depuis le navigateur. */
  const EXT = { "image/jpeg": "jpg", "image/png": "png", "image/webp": "webp", "application/pdf": "pdf" };
  C.deposerPhoto = async function (file, sorte) {
    const sb = await charger(); if (!sb || !EXT[file.type] || !/^(photo|tarifs|logo)$/.test(sorte)) return { motif: "eteint" };
    const j = jetonVisite;
    if (!projetConnecte && !j) return { motif: "projet" };
    const r = await sb.rpc("hood_depot_photos", { p_jeton: projetConnecte ? null : j, p_projet: projetConnecte || null });
    if (r.error || !r.data) return { motif: "reseau" };
    if (!r.data.depot) return { motif: String(r.data.motif || "projet") };
    const fichier = sorte + "-" + Date.now() + "-" + Math.random().toString(36).slice(2, 8) + "." + EXT[file.type];
    const u = await sb.storage.from("photos-projets").upload(r.data.depot + "/" + fichier, file, { contentType: file.type, upsert: false });
    return u.error ? { motif: "reseau" } : { fichier: fichier };
  };

  C.session = async function () {
    const sb = await charger(); if (!sb) return null;
    const { data } = await sb.auth.getSession();
    return data.session;
  };

  /* Espace client : sites du compte connecté (19 Nov. 2026 : plusieurs sites avec la même adresse),
     le site choisi (projetId) ou le dernier modifié, et les factures. */
  C.monEspace = async function (projetId) {
    const sb = await charger(); if (!sb) return null;
    if (!(await C.session())) return null;
    const ok = typeof projetId === "string" && /^[0-9a-f-]{36}$/.test(projetId);
    const r = await sb.rpc("hood_mon_espace", ok ? { p_projet: projetId } : {});
    if (r.error || !r.data) return null;
    projetConnecte = r.data.projet && r.data.projet.statut === "en_cours" ? r.data.projet.id : null;
    return r.data;
  };

  /* HOO-212 : lien de parrainage du client connecté. La base ne le donne qu'à un compte qui a au moins
     un site payé ; sinon (ou si la fonction n'existe pas encore) : null, et rien n'est affiché. */
  C.monParrainage = async function () {
    const sb = await charger(); if (!sb) return null;
    if (!(await C.session())) return null;
    const r = await sb.rpc("hood_mon_parrainage", {});
    if (r.error || !r.data || !/^[A-Z0-9]{3,20}$/.test(r.data.code || "")) return null;
    return { code: r.data.code };
  };

  /* HOO-273 : modifier un site en ligne. La base décide de tout (compte, site payé et en ligne, plafonds, champs permis) ;
     tant qu'elle ne connaît pas ces fonctions, ou si c'est éteint, l'espace client reste comme avant. */
  const idOk = p => typeof p === "string" && /^[0-9a-f-]{36}$/.test(p);
  async function lireSite(fonction, projet) {
    const sb = await charger(); if (!sb || !idOk(projet) || !(await C.session())) return null;
    const r = await sb.rpc(fonction, { p_projet: projet });
    return r.error ? null : r.data;
  }
  C.monSite = projet => lireSite("hood_mon_site", projet);
  C.mesDemandes = projet => lireSite("hood_mes_demandes", projet);
  C.deposerPhotoSite = async function (projet, file) {
    const sb = await charger(); if (!sb || !idOk(projet) || !/^image\/(jpeg|png|webp)$/.test(file.type)) return { motif: "eteint" };
    const r = await sb.rpc("hood_modification_depot", { p_projet: projet });
    if (r.error || !r.data) return { motif: "reseau" };
    if (!r.data.depot) return { motif: String(r.data.motif || "projet") };
    const fichier = "photo-" + Date.now() + "-" + Math.random().toString(36).slice(2, 8).padEnd(6, "0") + "." + EXT[file.type];
    const u = await sb.storage.from("photos-projets").upload(r.data.depot + "/" + fichier, file, { contentType: file.type, upsert: false });
    return u.error ? { motif: "reseau" } : { fichier: fichier };
  };
  /* Publier, revenir en arrière, ou demander à HOOD : fonction serveur « site-modifier ». Rend sa réponse, ou null si elle ne répond pas. */
  C.modifierSite = async function (action, projet, plus) {
    const s = await C.session(); if (!s) return { motif: "connexion" };
    try {
      const r = await fetch(C.url + "/functions/v1/site-modifier", { method: "POST", signal: AbortSignal.timeout ? AbortSignal.timeout(150000) : undefined,
        headers: { "content-type": "application/json", apikey: C.cle, authorization: "Bearer " + s.access_token }, body: JSON.stringify(Object.assign({ action: action, projet: projet }, plus || {})) });
      return await r.json();
    } catch (e) { return null; }
  };

  /* Lien magique pour un client qui revient (pas de nouveau compte ici). */
  C.recevoirLien = async function (email) {
    const sb = await charger(); if (!sb) return false;
    return envoyerLien(sb, email, false);
  };

  /* Lien reçu par mail : il mène à espace.html?token_hash=…&type=email.
     La connexion ne se fait qu'au clic du visiteur sur « Ouvrir mon espace »,
     pour qu'un antivirus de messagerie qui ouvre le lien ne l'use pas. */
  C.verifier = async function (tokenHash, type) {
    const sb = await charger(); if (!sb) return false;
    const r = await sb.auth.verifyOtp({ token_hash: tokenHash, type: type || "email" });
    return !r.error;
  };

  C.deconnecter = async function () {
    const sb = await charger(); if (!sb) return;
    await sb.auth.signOut(); C.oublierJeton(); projetConnecte = null;
  };

  /* Prêt à l'emploi quand Supabase a lu le lien magique dans l'adresse. */
  C.pret = () => charger().then(sb => sb ? sb.auth.getSession() : null).catch(() => null);
})();
