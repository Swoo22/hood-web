/* HOOD, espace client : le site en ligne d'un client (HOO-273 et HOO-275, 16 déc. 2026).
   - « Modifier mon site » ouvre l'éditeur (/maquette?modifier=1) ;
   - « Revenir à la version d'avant », historique ;
   - « Faites-le pour moi » : une demande fermée, au prix de l'annexe A des CGV v3, calculé ici pour l'affichage et vérifié par la base.
   La base décide de tout. Tant qu'elle répond « éteint », rien de tout cela ne s'affiche. */
(function () {
  "use strict";
  const C = window.HOOD_COMPTE, CGV = "v3-2026-12-16";
  const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const jour = d => new Date(/^\d{4}-\d\d-\d\d$/.test(d) ? d + "T12:00:00" : d).toLocaleDateString("fr-FR", { day: "numeric", month: "long" });
  const moment = d => { const t = new Date(d); return isNaN(t) ? "" : jour(d) + " à " + t.getHours() + " h " + String(t.getMinutes()).padStart(2, "0"); };
  const euros = c => (c / 100).toLocaleString("fr-FR", { minimumFractionDigits: c % 100 ? 2 : 0 }) + " €";
  const mots = s => (String(s || "").trim().match(/\S+/g) || []).length;
  const s_ = n => n > 1 ? "s" : "";
  /* Plus d'adresse contact@ affichée dans l'espace client (décision de Steve du 8 déc., HOO-243 à HOO-245) : le client répond à un de nos mails. */
  const CONTACT = "Répondez simplement à l'un de nos mails : l'équipe vous répond.";
  const MOTIF = {
    eteint: "C'est fermé pour l'instant. Réessayez un peu plus tard.", connexion: "Votre session a expiré. Rechargez la page et reconnectez-vous.", projet: "Votre session a expiré. Rechargez la page et reconnectez-vous.",
    pas_en_ligne: "Votre site n'est pas encore en ligne.", abonnement: "Votre abonnement n'est pas en cours. " + CONTACT, en_cours: "Une publication est déjà en route. Réessayez dans une minute.",
    plafond_jour: "Trop de demandes aujourd'hui. Réessayez demain.", rien_avant: "Il n'y a pas de version d'avant.", lignes: "Votre demande est incomplète ou trop longue.", photo_absente: "Une photo n'est pas arrivée jusqu'à nous. Ajoutez-la de nouveau.",
    page_inconnue: "Cette page n'existe plus sur votre site. Rechargez la page.", cgv: "Les conditions ont changé. Rechargez la page.", plafond_projet: "Nombre maximum de photos atteint. " + CONTACT, plafond_site: "L'envoi de photos est complet pour aujourd'hui. Réessayez demain."
  };
  const PANNE = "Un souci de notre côté. Réessayez dans une minute.";
  const QUOI = {
    texte: ["Un texte", "Quel texte, et où ?", "Le nouveau texte, tel qu'il doit apparaître"], photo: ["Une photo", "Quelle photo remplacer ?", ""],
    horaires: ["Mes horaires", "", "Vos horaires, jour par jour"], prix: ["Une ligne de prix", "Quelle ligne ?", "La ligne et son prix"],
    coordonnee: ["Une coordonnée", "", "Votre nouveau téléphone, adresse ou e-mail"], mentions: ["Mes mentions légales", "", "Ce qui a changé : nom, adresse du siège, gérant…"]
  };

  /* Une photo : au moins 1 000 pixels, allégée avant l'envoi. */
  async function photo(projet, f) {
    if (!/^image\/(jpeg|png|webp)$/.test(f.type)) return { dit: "Ce format n'est pas accepté : JPG, PNG ou WebP." };
    if (f.size > 25 * 1048576) return { dit: "Cette photo est trop lourde." };
    const u = URL.createObjectURL(f), im = await new Promise(r => { const i = new Image(); i.onload = () => r(i); i.onerror = () => r(null); i.src = u; });
    if (!im) return { dit: "Cette photo n'a pas pu être lue." };
    const w = im.naturalWidth, h = im.naturalHeight;
    if (Math.max(w, h) < 1000) return { dit: `Cette photo est trop petite (${w} × ${h} pixels) : il faut au moins 1 000 pixels.` };
    let g = f;
    if (Math.max(w, h) > 2400 || f.size > 3 * 1048576) {
      const s = Math.min(1, 2400 / Math.max(w, h)), c = document.createElement("canvas"); c.width = Math.round(w * s); c.height = Math.round(h * s);
      const x = c.getContext("2d"); x.fillStyle = "#fff"; x.fillRect(0, 0, c.width, c.height); x.drawImage(im, 0, 0, c.width, c.height); g = null;
      for (const q of [0.85, 0.75, 0.6]) { const b = await new Promise(r => c.toBlob(r, "image/jpeg", q)); if (b && b.size <= 5 * 1048576) { g = new File([b], "photo.jpg", { type: "image/jpeg" }); break; } }
      if (!g) return { dit: "Cette photo n'a pas pu être allégée. Essayez-en une autre." };
    }
    const r = await C.deposerPhotoSite(projet, g).catch(() => null);
    return r && r.fichier ? { fichier: r.fichier, vue: u } : { dit: MOTIF[r && r.motif] || "La photo n'a pas pu être envoyée. Réessayez." };
  }

  window.HOOD_MON_SITE = async function (boite, projet, retourPaiement) {
    /* HOO-288 : revenu de Stripe sans payer, le client retrouve tout de suite ses changements offerts (la page de paiement est fermée d'abord). */
    if (retourPaiement === "annulee") await C.modifierSite("abandonner", projet);
    const [site, dem] = await Promise.all([C.monSite(projet).catch(() => null), C.mesDemandes(projet).catch(() => null)]);
    if (!site) return false;
    const peutModifier = !!site.modifiable, peutDemander = !!(dem && dem.possible), hist = site.historique || [], demandes = (dem && dem.demandes) || [];
    if (!peutModifier && !peutDemander && !hist.length && !demandes.length) return false;
    const n = site.publications_restantes, OFF = d => d && d.possible && d.offerts ? d.offerts : { restants: 0 };
    let off = OFF(dem);
    const etat = d => d.statut === "faite" ? "Fait le " + jour(d.faite_le) : d.statut === "annulee" ? "Annulée" : "En cours, au plus tard le " + jour(d.echeance_le);
    /* Essai d'Aymeric, 17 déc. : dire ce qui a été demandé et ce qui a changé, pas seulement « 1 texte ». */
    const cite = s => "« " + esc(s) + " »";
    const demande = l => l.n === "bloc" ? "Un bloc" + (l.t ? " : " + cite(l.t) : "") : l.n === "page" ? "Une page" + (l.o ? " : " + cite(l.o) : "") : (QUOI[l.q] || ["Un changement"])[0] + (l.ou ? ", " + cite(l.ou) : "") + (l.c ? " : " + cite(l.c) : "");
    const lignesDe = d => (d.lignes || []).map(l => `<br><span class="small">${demande(l)}</span>`).join("");
    const detail = x => `<br><span class="small">${esc(x.quoi)}${x.apres ? " : " + cite(x.apres) : ""}${x.avant ? (x.apres ? ", avant : " : " retiré : ") + cite(x.avant) : ""}</span>`;
    const ouvertes = demandes.filter(d => d.statut === "a_faire"), closes = demandes.filter(d => d.statut !== "a_faire"), prevu = site.retour_prevu || {}, revenu = !!(hist[0] && hist[0].retour);
    const cible = prevu.le ? (prevu.depart ? "la version de départ, du " : "la version du ") + moment(prevu.le) : "la version d'avant";
    const contenu = d => [d.changements ? d.changements + " changement" + s_(d.changements) : "", d.blocs ? d.blocs + " bloc" + s_(d.blocs) : "", d.pages ? d.pages + " page" + s_(d.pages) : ""].filter(Boolean).join(", ");
    boite.innerHTML = `<p><b>${esc(site.domaine)}</b> · <a href="https://${esc(site.domaine)}" target="_blank" rel="noopener">Voir mon site</a></p>
      <p class="small" id="ms-info" role="status">${retourPaiement === "payee" ? "<b>Merci, c'est payé.</b> On applique votre demande sous 72 heures." : retourPaiement === "annulee" ? "Le paiement n'a pas été fait : rien n'est commandé." + (off.restants > 0 ? " Vos changements offerts sont gardés." : "") : ""}</p>
      ${peutModifier ? `<a class="btn" id="ms-modifier" href="/maquette?modifier=1&amp;projet=${encodeURIComponent(projet)}">Modifier mon site</a>
      <p class="small" style="margin-top:8px">${n > 0 ? `Il vous reste ${n} publication${s_(n)} ce mois-ci, compris${n > 1 ? "es" : "e"} dans votre abonnement.` : `Vous avez utilisé vos publications du mois. La prochaine est possible le ${esc(jour(site.prochaine_le))}.`}</p>` : ""}
      ${peutDemander ? `<p style="margin-bottom:0"><button type="button" class="btn clair" id="ms-demander" aria-expanded="false">Faites-le pour moi</button></p>
      <p class="small" style="margin-top:8px">Écrivez ce que vous voulez changer, on s'en occupe sous 72 heures. ${off.restants > 0 ? `${off.restants} changement${s_(off.restants)} offert${s_(off.restants)} jusqu'au ${esc(jour(off.jusquau))}.` : `Un changement : ${euros(dem.prix.changement)}. Un bloc en plus : ${euros(dem.prix.bloc)}. Une page en plus : ${euros(dem.prix.page)}.`}</p>
      <form id="ms-form" class="ph-no-capture" hidden novalidate></form>` : ""}
      ${ouvertes.length ? `<div class="ph-no-capture" id="ms-encours" style="margin-top:18px"><b>Vos demandes en cours</b><ul class="f">
        ${ouvertes.map(d => `<li><span>${esc(contenu(d))}${lignesDe(d)}<br><span class="small">Reçue le ${esc(moment(d.le))} · Faite au plus tard le ${esc(jour(d.echeance_le))}</span></span><span>${d.montant_centimes ? euros(d.montant_centimes) : "Offert"}</span></li>`).join("")}</ul></div>` : ""}
      ${hist.length || closes.length ? `<details class="hist ph-no-capture"><summary>Historique</summary><ul class="f">
        ${closes.map(d => `<li><span>Demande : ${esc(contenu(d))}${lignesDe(d)}<br><span class="small">Reçue le ${esc(jour(d.le))} · ${esc(etat(d))}</span></span><span>${d.montant_centimes ? euros(d.montant_centimes) : "Offert"}</span></li>`).join("")}
        ${hist.map(h => `<li><span>${h.retour ? "Retour à la version d'avant" : esc(h.resume || "Modification")}${(h.details || []).map(detail).join("")}<br><span class="small">Publié le ${esc(moment(h.le))} par ${esc(h.par)}</span></span></li>`).join("")}</ul></details>` : ""}
      ${site.retour_possible ? `<div style="margin:14px 0 0"><button type="button" class="link" id="ms-retour" aria-expanded="false">${revenu ? "Revenir encore en arrière" : "Revenir à la version d'avant"}</button>
      <div class="dem" id="ms-sur" hidden style="margin-top:10px"><p style="margin:0"><b>Remettre en ligne ${esc(cible)} ?</b></p>
        <p class="small" style="margin:0">${revenu ? "Votre site est déjà revenu en arrière une fois : celui-ci remonterait encore plus loin. " : ""}Cela ne compte pas dans vos publications.</p>
        ${(prevu.le ? prevu.enleve_hood : hist[0] && hist[0].par === "HOOD" && !hist[0].retour) ? `<p class="small ko" style="margin:0">Attention : la dernière version a été faite par HOOD, à votre demande. Si vous revenez à la version d'avant, ce changement disparaît de votre site.</p>` : ""}
        <div class="plus"><button type="button" class="btn petit" id="ms-oui">Oui, la remettre en ligne</button><button type="button" class="btn clair petit" id="ms-non">Annuler</button></div></div></div>` : ""}`;
    const $ = id => boite.querySelector("#" + id), info = (h, ko) => { const e = $("ms-info"); e.innerHTML = h; e.classList.toggle("ko", !!ko); e.classList.toggle("dit", !!h); };
    /* Une réponse se voit toujours : l'écran remonte jusqu'à elle (avant : elle s'affichait tout en haut, hors de vue). */
    const montrer = (h, ko) => { info(h, ko); const e = $("ms-info"); e.tabIndex = -1; e.focus({ preventScroll: true }); e.scrollIntoView({ block: "center" }); };
    const refaire = async h => { await window.HOOD_MON_SITE(boite, projet); montrer(h); };
    if (retourPaiement) setTimeout(() => montrer($("ms-info").innerHTML), 0);

    /* Revenir en arrière : on dit quelle version revient, puis on demande. Ne compte pas dans les publications. */
    const br = $("ms-retour"); if (br) {
      const sur = $("ms-sur"), ouvrir = o => { sur.hidden = !o; br.setAttribute("aria-expanded", String(o)); if (o) { $("ms-oui").focus({ preventScroll: true }); sur.scrollIntoView({ block: "nearest" }); } else br.focus({ preventScroll: true }); };
      br.addEventListener("click", () => ouvrir(sur.hidden)); $("ms-non").addEventListener("click", () => ouvrir(false));
      $("ms-oui").addEventListener("click", async () => {
        $("ms-oui").disabled = $("ms-non").disabled = br.disabled = true; montrer("Votre site se met à jour. Cela prend moins d'une minute.");
        const r = await C.modifierSite("retour", projet);
        if (r && r.resultat === "ok") return refaire(`<b>C'est fait : ${esc(cible)} est en ligne.</b>`);
        $("ms-oui").disabled = $("ms-non").disabled = br.disabled = false; sur.hidden = true; montrer((r && MOTIF[r.motif]) || PANNE, 1);
      });
    }

    if (!peutDemander) return true;
    const form = boite.querySelector("#ms-form"); let lignes = [], nid = 0;
    const PRIX = dem.prix, pages = dem.pages || [];
    const total = () => { const c = lignes.filter(l => l.n === "changement").length; return Math.max(0, c - off.restants) * PRIX.changement + lignes.filter(l => l.n === "bloc").length * PRIX.bloc + lignes.filter(l => l.n === "page").length * PRIX.page; };
    const vignettes = (l, cle) => `<div class="ph">${l.map((p, i) => `<span><img src="${esc(p.vue)}" alt=""><button type="button" data-photo-x="${cle}:${i}" aria-label="Retirer la photo ${i + 1}">×</button></span>`).join("")}</div>`;
    const choisir = (cle, t) => `<label class="btn clair petit">${t}<input type="file" accept="image/jpeg,image/png,image/webp" data-photo="${cle}"></label>`;
    const champBloc = (b, cle) => `<label>Titre<input type="text" maxlength="80" data-c="${cle}.t" value="${esc(b.t)}"></label><label>Texte, 150 mots au plus<textarea rows="4" maxlength="1500" data-c="${cle}.x">${esc(b.x)}</textarea></label>${vignettes(b.p, cle)}${b.p.length < 6 ? choisir(cle, "Ajouter une photo") : ""}`;
    const carte = (l, i) => {
      const cle = String(i), tete = t => `<div class="dt"><b>${t}</b><button type="button" class="link" data-retirer="${i}">Retirer</button></div>`;
      if (l.n === "changement") { const q = QUOI[l.q]; return `<div class="dem">${tete("Un changement")}
        <label>Quoi ?<select data-c="${cle}.q">${Object.keys(QUOI).map(k => `<option value="${k}"${k === l.q ? " selected" : ""}>${QUOI[k][0]}</option>`).join("")}</select></label>
        ${q[1] ? `<label>${q[1]}<input type="text" maxlength="200" data-c="${cle}.ou" value="${esc(l.ou)}"></label>` : ""}
        ${l.q === "photo" ? vignettes(l.p, cle) + (l.p.length ? "" : choisir(cle, "Choisir la photo")) : `<label>${q[2]}<textarea rows="4" maxlength="1500" data-c="${cle}.c">${esc(l.c)}</textarea></label>`}</div>`; }
      if (l.n === "bloc") return `<div class="dem">${tete("Un bloc en plus")}<p class="small">Un titre, un texte, 6 photos au plus.</p>
        ${pages.length ? `<label>Où ?<select data-c="${cle}.pg"><option value="">Page d'accueil</option>${pages.map(p => `<option value="${esc(p.s)}"${p.s === l.pg ? " selected" : ""}>Page « ${esc(p.o)} »</option>`).join("")}</select></label>` : ""}${champBloc(l, cle)}</div>`;
      return `<div class="dem">${tete("Une page en plus")}<p class="small">3 blocs au plus, et son onglet dans le menu.</p><label>Nom de l'onglet<input type="text" maxlength="24" data-c="${cle}.o" value="${esc(l.o)}"></label>
        ${l.b.map((b, j) => `<div class="dt"><b>Bloc ${j + 1}</b>${j ? `<button type="button" class="link" data-bloc-x="${i}:${j}">Retirer</button>` : ""}</div>${champBloc(b, i + ".b." + j)}`).join("")}
        ${l.b.length < 3 ? `<button type="button" class="link" data-bloc="${i}">Ajouter un bloc à cette page</button>` : ""}</div>`;
    };
    const ou = cle => { const k = cle.split("."); return k.length > 1 && k[1] === "b" ? lignes[k[0]].b[k[2]] : lignes[k[0]]; };
    const bouton = () => { const b = $("dem-ok"); if (!b) return; const t = total(); b.textContent = t ? "Payer " + euros(t) : "Envoyer ma demande";
      /* À 0 €, pas de case à cocher : rien n'est commandé. Les conditions restent citées à côté du bouton. */
      $("dem-ck").hidden = !t; $("dem-gratuit").hidden = !!t; const c = lignes.filter(l => l.n === "changement").length, o = Math.min(c, off.restants);
      $("dem-total").innerHTML = `Total : <b>${euros(t)}</b>${o ? ` <span class="small">(${o} changement${s_(o)} offert${s_(o)})</span>` : ""}`; };
    function dessiner(dit) {
      form.hidden = false;
      const nc = lignes.filter(l => l.n === "changement").length, choix = (n, t, prix, d) => `<button type="button" class="choix" data-plus="${n}"><span><b>${t}</b><span class="small">${d}</span></span><b>${prix}</b></button>`;
      const plus = lignes.length < 15 ? `<div class="ajouts"><b>${lignes.length ? "Ajouter autre chose" : "Que voulez-vous ?"}</b>${choix("changement", nc ? "Un autre changement" : "Un changement", off.restants > nc ? "Offert" : euros(PRIX.changement), "Un texte, une photo, des horaires, un prix ou une coordonnée déjà sur votre site.")}${choix("bloc", "Un bloc en plus", euros(PRIX.bloc), "Une nouvelle partie sur une page : un titre, un texte et des photos.")}${choix("page", "Une page en plus", euros(PRIX.page), "Un nouvel onglet dans votre menu, avec 3 blocs au plus.")}</div>` : "";
      form.innerHTML = lignes.map(carte).join("") + (lignes.length ? `<p class="small">On applique votre demande une fois, telle que vous l'avez écrite, sous 72 heures. Si vous changez d'avis ensuite, c'est un nouveau changement. Une erreur de notre part se corrige gratuitement.</p>
        <p id="dem-total"></p><p class="small" id="dem-gratuit">Rien à payer. Votre demande suit nos <a href="/cgv" target="_blank" rel="noopener">conditions générales de vente</a>.</p><label class="ck" id="dem-ck"><input type="checkbox" id="dem-cgv"><span>J'accepte les <a href="/cgv" target="_blank" rel="noopener">conditions générales de vente</a> et je commande pour mon activité professionnelle.</span></label><button type="submit" class="btn" id="dem-ok"></button>` : "") + `<p class="small ko" id="dem-msg" role="status">${dit || ""}</p>` + plus;
      bouton();
    }
    /* Ce qui manque, dit avant de payer. */
    function manque() {
      const lien = s => /https?:\/\/|www\./i.test(s), bloc = (b, ou) => !b.t.trim() ? `Donnez un titre ${ou}.` : !b.x.trim() && !b.p.length ? `Ajoutez un texte ou une photo ${ou}.` : mots(b.x) > 150 ? `Le texte ${ou} fait ${mots(b.x)} mots : 150 au plus.` : lien(b.t + " " + b.x) ? `Retirez le lien internet du texte ${ou}.` : "";
      for (const l of lignes) {
        if (JSON.stringify(l, (k, v) => k === "vue" ? undefined : v).match(/[<>]/)) return "Retirez les signes < et > de votre demande.";
        if (l.n === "changement") { const q = QUOI[l.q]; if (["texte", "prix", "photo"].includes(l.q) && !l.ou.trim()) return "Répondez à « " + q[1] + " »"; if (l.q === "photo" ? !l.p.length : !l.c.trim()) return l.q === "photo" ? "Choisissez la nouvelle photo." : "Écrivez ce qu'il faut mettre : « " + q[2] + " »."; if (mots(l.c) > 150) return `Votre texte fait ${mots(l.c)} mots : 150 au plus par changement.`; }
        else if (l.n === "bloc") { const m = bloc(l, "à votre bloc"); if (m) return m; }
        else { if (!l.o.trim()) return "Donnez un nom à l'onglet de votre page."; if (pages.some(p => p.o.toLowerCase() === l.o.trim().toLowerCase())) return "Vous avez déjà une page de ce nom."; for (let j = 0; j < l.b.length; j++) { const m = bloc(l.b[j], "au bloc " + (j + 1) + " de votre page"); if (m) return m; } }
      }
      return !total() || $("dem-cgv").checked ? "" : "Cochez la case des conditions générales de vente pour continuer.";
    }
    const ph = p => p.map(x => x.fichier), SEP = new RegExp("[" + String.fromCharCode(8232, 8233) + "]", "g"), net = s => s.replace(SEP, "\n").trim();
    const envoi = l => l.n === "changement" ? Object.assign({ n: l.n, q: l.q }, QUOI[l.q][1] ? { ou: net(l.ou) } : {}, l.q === "photo" ? { p: l.p[0].fichier } : { c: net(l.c) })
      : l.n === "bloc" ? { n: l.n, pg: l.pg, t: net(l.t), x: net(l.x), p: ph(l.p) } : { n: l.n, o: net(l.o), b: l.b.map(b => ({ t: net(b.t), x: net(b.x), p: ph(b.p) })) };
    const neuf = { changement: () => ({ n: "changement", q: "texte", ou: "", c: "", p: [] }), bloc: () => ({ n: "bloc", pg: "", t: "", x: "", p: [] }), page: () => ({ n: "page", o: "", b: [{ t: "", x: "", p: [] }] }) };

    const relire = async () => { const d = await C.mesDemandes(projet).catch(() => null); if (d) { off = OFF(d); dem.en_attente = d.en_attente; } };
    /* Retour du navigateur depuis Stripe : la page revient telle quelle, bouton compris. On le rend cliquable. */
    window.addEventListener("pageshow", e => { const b = $("dem-ok"); if (e.persisted && b && b.disabled) { b.disabled = false; $("dem-msg").textContent = ""; } });
    $("ms-demander").addEventListener("click", async () => { const b = $("ms-demander"); if (!form.hidden) { form.hidden = true; b.setAttribute("aria-expanded", "false"); return; }
      /* Le formulaire s'ouvre prêt à écrire : le cas le plus courant, un changement. Le bloc et la page se choisissent dessous. */
      /* Un paiement commencé et pas terminé : on l'abandonne avant de rouvrir le formulaire, pour afficher le bon prix. */
      if (dem.en_attente) { b.disabled = true; await C.modifierSite("abandonner", projet); await relire(); b.disabled = false; }
      info(""); if (!lignes.length) lignes.push(neuf.changement()); dessiner(); b.setAttribute("aria-expanded", "true"); form.scrollIntoView({ block: "nearest" }); const c = form.querySelector("select"); if (c) c.focus({ preventScroll: true }); });
    const vierge = l => l.n === "changement" && !l.ou.trim() && !l.c.trim() && !l.p.length;
    form.addEventListener("input", e => { const c = e.target.dataset.c; if (!c || e.target.tagName === "SELECT") return; const i = c.lastIndexOf("."); ou(c.slice(0, i))[c.slice(i + 1)] = e.target.value; });
    form.addEventListener("change", async e => {
      const t = e.target;
      if (t.dataset.c && t.tagName === "SELECT") { const i = t.dataset.c.lastIndexOf("."); ou(t.dataset.c.slice(0, i))[t.dataset.c.slice(i + 1)] = t.value; if (/\.q$/.test(t.dataset.c)) dessiner(); return; }
      if (t.dataset.photo === undefined || !t.files[0]) return;
      const b = ou(t.dataset.photo), moi = ++nid; t.disabled = true; $("dem-ok").disabled = true; $("dem-msg").textContent = "Envoi de la photo…";
      const r = await photo(projet, t.files[0]); if (r.fichier) b.p.push(r); if (moi === nid) { const coche = $("dem-cgv").checked; dessiner(r.dit); $("dem-cgv").checked = coche; }
    });
    form.addEventListener("click", e => {
      const t = e.target.closest("button"); if (!t) return; const d = t.dataset;
      if (d.plus) { if (d.plus !== "changement" && lignes.length === 1 && vierge(lignes[0])) lignes = []; /* un bloc ou une page seulement : le changement resté vide s'en va */ lignes.push(neuf[d.plus]()); } else if (d.retirer !== undefined) lignes.splice(+d.retirer, 1); else if (d.bloc !== undefined) lignes[+d.bloc].b.push({ t: "", x: "", p: [] });
      else if (d.blocX) { const k = d.blocX.split(":"); lignes[k[0]].b.splice(+k[1], 1); } else if (d.photoX) { const i = d.photoX.lastIndexOf(":"); ou(d.photoX.slice(0, i)).p.splice(+d.photoX.slice(i + 1), 1); } else return;
      dessiner();
      if (d.plus) { const x = form.querySelectorAll(".dem"); const f = x[x.length - 1].querySelector("select,input,textarea"); if (f) f.focus(); }
    });
    form.addEventListener("submit", async e => {
      e.preventDefault(); const m = manque(); if (m) { $("dem-msg").textContent = m; return; }
      const b = $("dem-ok"); if (b.disabled) return; b.disabled = true; $("dem-msg").textContent = "Un instant…";
      const r = await C.modifierSite("demander", projet, { lignes: lignes.map(envoi), montant: total(), cgv: CGV });
      if (r && typeof r.url === "string" && /^https:\/\/checkout\.stripe\.com\//.test(r.url)) { location.href = r.url; return; }
      if (r && r.resultat === "ok") return refaire("<b>Demande reçue.</b> On l'applique sous 72 heures. Elle est dans « Vos demandes en cours ».");
      b.disabled = false;
      if (r && r.motif === "prix_change") { const avant = total(); await relire(); return dessiner(total() === avant ? "Le prix a changé entre-temps. Rechargez la page." : `Le prix est maintenant de ${euros(total())}. Vérifiez, puis envoyez de nouveau.`); }
      $("dem-msg").innerHTML = r && r.motif === "ligne_refusee" ? `La partie ${Number(r.rang) || 1} de votre demande contient un lien ou un signe que le site n'accepte pas.` : (r && MOTIF[r.motif]) || PANNE;
    });
    return true;
  };
})();
