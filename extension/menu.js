// menu.js — le menu sous l'icône : envoyer la page, valider les notes prêtes, archive et signalements.

const HOTE = "com.envoyer_obsidian.relais";
const $ = (s, r = document) => r.querySelector(s);
let etat = { cours: [], actives: [], archive: [] };
let pageMoodle = false;                    // l'onglet actif est une page de cours Moodle
let planCours = [];
let notionsAReunir = [];
let moodleIdPage = "";                    // identifiant Moodle du cours de la page ouverte ("" hors d'une page de cours)
const coursDeplies = new Set();           // cours dépliés à la main dans « Plan de cours » (gardés entre deux rafraîchissements)
let plansCours = [];                      // plan_etat().plans : propositions de l'IA par cours
let dernierPlanVu = null;
const messagesDecision = {};              // dernier retour de décision, par slug : survit au re-rendu
const messagesPlan = {};                 // statut de chaque carte du Plan, par slug : survit au re-rendu
const DUREE_MESSAGE_PLAN = 2 * 60 * 1000;
const TYPES_RESSOURCE = { resource: "Fichier", url: "Lien", folder: "Dossier", page: "Page", book: "Livre" };

function relais(msg) {
  return new Promise((resolve) => {
    chrome.runtime.sendNativeMessage(HOTE, msg, (rep) => {
      if (chrome.runtime.lastError) resolve({ ok: false, erreur: "Relais injoignable : " + chrome.runtime.lastError.message });
      else resolve(rep || { ok: false, erreur: "réponse vide du relais" });
    });
  });
}

function dateCourte(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  return d.toLocaleDateString("fr-CH") + " " + d.toLocaleTimeString("fr-CH", { hour: "2-digit", minute: "2-digit" });
}

function duree(s) {
  if (s == null) return "";
  return s < 60 ? `${s} s` : `${Math.floor(s / 60)} min ${String(s % 60).padStart(2, "0")}`;
}

function texteMesures(m) {
  if (!m) return "";
  const parts = [];
  if (m.duree_s != null) parts.push("Durée : " + duree(m.duree_s));
  if (m.cout_usd != null) parts.push("Coût : " + Number(m.cout_usd).toFixed(2) + " USD");
  return parts.join(" · ");
}

function poserStatut(el, texte, type) {
  el.textContent = texte || "";
  el.className = "statut" + (type ? " " + type : "");
  el.dataset.pose = String(Date.now());
}

// Un message de carte retient le rafraîchissement des notes : sans type (action en vol, « Placement… ») tant qu'il
// est là, avec un type (ok / err) pendant DUREE_MESSAGE_CARTE seulement, pour qu'une erreur ne fige pas la carte.
const DUREE_MESSAGE_CARTE = 30 * 1000;
let rafraichirEnAttente = false;          // un rafraîchissement a été reporté : le refaire dès que possible
function statutRetient(s) {
  if (!s.textContent.trim()) return false;
  if (!/\b(ok|err)\b/.test(s.className)) return true;
  return Date.now() - Number(s.dataset.pose || 0) < DUREE_MESSAGE_CARTE;
}

// ── Page courante ────────────────────────────────────────────────

async function initPage() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  $("#page-titre").textContent = tab ? tab.title : "";
  let type = "Page web";
  if (tab && /\.pdf(\?|#|$)/i.test(tab.url || "")) type = "PDF";
  else if (tab) {
    try {
      const [r] = await chrome.scripting.executeScript({ target: { tabId: tab.id }, func: () => document.contentType });
      if (r && String(r.result).includes("pdf")) type = "PDF";
    } catch (e) {
      type = "Non capturable";
      $("#btn-convertir").disabled = true;
    }
  }
  $("#page-type").textContent = type;
  let chemin = "";
  try { chemin = new URL((tab && tab.url) || "").pathname; } catch (e) { /* adresse illisible */ }
  if (chemin.includes("/course/view.php")) {
    pageMoodle = true;
    try { moodleIdPage = new URL(tab.url).searchParams.get("id") || ""; } catch (e) { moodleIdPage = ""; }
    $("#plan-hors-moodle").hidden = true;
    $("#zone-planifier").hidden = false;
    $("#plan-page-titre").textContent = tab.title || "";
    $("#btn-planifier").onclick = () => {
      $("#btn-planifier").disabled = true;
      poserStatut($("#statut-plan"), "Lecture de la page Moodle…");
      chrome.runtime.sendMessage({ cmd: "planifier", tabId: tab.id });
    };
    $("#btn-confirmer-cours").onclick = () => {
      const cours = $("#cours-plan").value, r = dernierPlanVu && dernierPlanVu.reponse;
      if (!cours || !r) return;
      $("#btn-confirmer-cours").disabled = true;
      poserStatut($("#statut-plan"), "Envoi au relais…");
      chrome.runtime.sendMessage({ cmd: "planifier_confirmer", moodle_id: r.moodle_id, cours_vault: cours });
    };
    $("#cours-plan").onchange = () => { $("#btn-confirmer-cours").disabled = !$("#cours-plan").value; };
  }
  $("#btn-convertir").onclick = async () => {
    $("#btn-convertir").disabled = true;
    poserStatut($("#statut-envoi"), "Capture en cours…");
    chrome.runtime.sendMessage({ cmd: "convertir", tabId: tab.id });
  };
  if (pageMoodle) montrerVue("plan");      // sur une page de cours Moodle, le menu s'ouvre sur « Plan de cours »
}

async function afficherDernierEnvoi() {
  const { dernierEnvoi } = await chrome.storage.local.get("dernierEnvoi");
  if (!dernierEnvoi || Date.now() - dernierEnvoi.le > 10 * 60 * 1000) return;
  const type = dernierEnvoi.etat === "erreur" || dernierEnvoi.etat === "doublon" ? "err" : dernierEnvoi.etat === "ok" ? "ok" : "";
  poserStatut($("#statut-envoi"), dernierEnvoi.message, type);
  // Document déjà envoyé : rien n'est parti ; un bouton permet de convertir quand même.
  if (dernierEnvoi.etat === "doublon") {
    const b = document.createElement("button");
    b.className = "petit-bouton";
    b.textContent = "Convertir quand même";
    b.onclick = async () => {
      const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
      chrome.runtime.sendMessage({ cmd: "convertir", tabId: tab.id, forcer: true });
    };
    $("#statut-envoi").append(" ", b);
  }
  if (dernierEnvoi.etat === "envoi") $("#btn-convertir").disabled = true;
  else if ($("#page-type").textContent !== "Non capturable") $("#btn-convertir").disabled = false;
}

async function afficherDernierPlan() {
  if (!pageMoodle) return;
  const { dernierPlan } = await chrome.storage.local.get("dernierPlan");
  dernierPlanVu = dernierPlan || null;
  const choix = $("#choix-cours");
  if (!dernierPlan || Date.now() - dernierPlan.le > 10 * 60 * 1000) { choix.hidden = true; return; }
  const type = dernierPlan.etat === "erreur" ? "err" : dernierPlan.etat === "ok" ? "ok" : "";
  poserStatut($("#statut-plan"), dernierPlan.message, type);
  $("#btn-planifier").disabled = dernierPlan.etat === "envoi";
  choix.hidden = dernierPlan.etat !== "besoin_cours";
  if (dernierPlan.etat === "besoin_cours") {
    const sel = $("#cours-plan"), garde = sel.value;
    remplirCours(sel, garde || (dernierPlan.reponse && dernierPlan.reponse.cours_propose));
    $("#btn-confirmer-cours").disabled = !sel.value;
  }
}

chrome.storage.onChanged.addListener((ch) => {
  if (ch.dernierEnvoi) { afficherDernierEnvoi(); if (ch.dernierEnvoi.newValue.etat !== "envoi") charger(true); }
  if (ch.dernierPlan) {
    afficherDernierPlan();
    if (ch.dernierPlan.newValue && ch.dernierPlan.newValue.etat === "ok") chargerPlan();
  }
});

// ── Notes en cours et prêtes ─────────────────────────────────────

function carteSimple(f, pastille, classe, texte, boutons) {
  const d = document.createElement("div");
  d.className = "carte";
  d.innerHTML = `<div class="ligne"><span class="pastille ${classe}"></span><span class="titre"></span></div><div class="petit"></div><div class="boutons"></div>`;
  $(".pastille", d).textContent = pastille;
  $(".titre", d).textContent = f.titre || f.nom_fichier || f.url || f.id;
  $(".petit", d).textContent = texte;
  for (const [lib, fn, cls] of boutons || []) {
    const b = document.createElement("button");
    b.textContent = lib; if (cls) b.className = cls;
    b.onclick = fn;
    $(".boutons", d).appendChild(b);
  }
  return d;
}

const NATURES = ["cours", "exercice", "syllabus", "annexe", "quiz"];      // tags d'une note (programme/tags.py) ; « squelette » est posé par le programme
const ANCIENNES_NATURES = { corrige: "exercice", cas: "exercice", lecture: "annexe", article: "annexe", autre: "annexe" };
const LIBELLES_NATURE = { cours: "Cours", exercice: "Exercice", syllabus: "Syllabus", annexe: "Annexe", quiz: "Quiz", squelette: "Squelette" };
const FORMAT_DATE = /^\d{2}\.\d{2}\.\d{4}$/;

function champResume(libelle, el, classe, large) {
  const l = document.createElement("label");
  l.textContent = libelle;
  el.className = classe;
  l.appendChild(el);
  if (large) l.className = "large";
  return l;
}

function blocResume(d, f) {
  const zone = $(".resume-bloc", d), texte = $(".resume-texte", d), c = f.contenu || {};
  const ligne = (ou, cls, txt) => { const p = document.createElement("div"); p.className = "petit " + cls; p.textContent = txt; ou.appendChild(p); return p; };
  if (f.contenu_etat === "en_cours") { ligne(zone, "attente", "Résumé en cours…"); return; }
  if (f.contenu_etat === "erreur") { ligne(zone, "err", "Résumé indisponible : " + (f.contenu_erreur || "")); return; }
  if (f.contenu_etat !== "pret") return;
  if (c.question) { const q = ligne(texte, "question", ""); const b = document.createElement("b"); b.textContent = "Question : "; q.append(b, c.question); }
  if (c.idee_centrale) { const q = ligne(texte, "idee", ""); const b = document.createElement("b"); b.textContent = "Idée centrale : "; q.append(b, c.idee_centrale); }
  const champs = document.createElement("div");
  champs.className = "champs-resume";
  const nat = document.createElement("select");
  // Tag : celui que dit le nom du document (« théorie » → cours, « Solution » → exercice…), sinon celui du résumé.
  const natureResume = f.nature_proposee || ANCIENNES_NATURES[c.nature] || c.nature;
  for (const n of NATURES) { const o = document.createElement("option"); o.value = n; o.textContent = LIBELLES_NATURE[n]; if (n === natureResume) o.selected = true; nat.appendChild(o); }
  const seance = document.createElement("input"); seance.type = "text"; seance.inputMode = "numeric"; seance.maxLength = 4; seance.placeholder = "ex. 10";
  const date = document.createElement("input"); date.type = "text"; date.placeholder = "JJ.MM.AAAA";
  // Préremplis, modifiables : les repères trouvés par le résumé, sinon ceux proposés à la réception (section Moodle, nom du document, date du jour).
  const rep = c.reperes || {};
  seance.value = String(rep.seance || f.seance_proposee || "");
  date.value = String(rep.date || f.date_proposee || "");
  const sujets = document.createElement("input"); sujets.type = "text";
  sujets.value = (Array.isArray(c.sujets) ? c.sujets : [])
    .map((s) => (s && typeof s.titre === "string" ? s.titre.replace(/;/g, ",").trim() : "")).filter(Boolean).join(" ; ");
  champs.append(champResume("Tag", nat, "res-nature"), champResume("Séance", seance, "res-seance"), champResume("Date", date, "res-date"));
  zone.appendChild(champs);
  texte.appendChild(champResume("Sujets (séparés par des points-virgules)", sujets, "res-sujets", true));
}

function etiquettesSaisies(d) {
  const e = { nature: $(".res-nature", d).value };
  const seance = $(".res-seance", d).value.trim(), date = $(".res-date", d).value.trim();
  if (seance) e.seance = seance;
  if (date) e.date_seance = date;
  e.sujets = $(".res-sujets", d).value.split(";").map((s) => s.trim()).filter(Boolean);
  return e;
}

/** Annonce courte d'un défaut connu ; un clic déplie le détail et donne accès au rapport gardé dans l'atelier. */
function annonceDefaut(f) {
  const det = document.createElement("details");
  det.className = "annonce";
  const s = document.createElement("summary");
  const n = f.alertes.length;
  s.textContent = `🔔 ${n} défaut${n > 1 ? "s" : ""} connu${n > 1 ? "s" : ""} sur cette note — voir`;
  det.appendChild(s);
  for (const a of f.alertes) { const p = document.createElement("p"); p.textContent = a; det.appendChild(p); }
  const b = document.createElement("button");
  b.className = "petit-bouton";
  b.textContent = "Ouvrir le rapport";
  b.title = "Le rapport, le PDF et la note sont gardés dans l'atelier, pour les essais et les réparations.";
  b.onclick = async () => { const r = await relais({ action: "ouvrir", id: f.id, quoi: "atelier" }); if (!r.ok) b.title = r.refus || r.erreur || ""; };
  det.appendChild(b);
  if (f.atelier) { const g = document.createElement("div"); g.className = "petit"; g.textContent = "Gardé dans l'atelier pour les essais."; det.appendChild(g); }
  return det;
}

function cartePrete(f) {
  const d = $("#modele-prete").content.firstElementChild.cloneNode(true);
  d.dataset.id = f.id;
  // Le document d'origine en titre de la carte : on sait d'un coup d'œil de quelle référence il s'agit.
  const source = $(".titre-source", d);
  source.textContent = (f.titre || f.nom_fichier || f.url || f.id).replace(/\.pdf$/i, "");
  source.title = (f.url ? f.url + "\n" : "") + "Reçue le " + dateCourte(f.recu_le);
  const sq = f.squelette || {};
  const avecNotes = sq.etat === "place";
  $(".nom", d).value = (avecNotes && sq.nom) || f.nom_propose || f.titre || "";
  const sel = $(".cours", d);
  remplirCours(sel, (avecNotes && sq.cours) || f.cours_propose);
  if (avecNotes) {
    $(".envoyer", d).textContent = "Envoyer avec mes notes";
    const info = document.createElement("div");
    info.className = "petit";
    info.className = "petit info-notes";
    info.textContent = "✍️ Vos notes du squelette seront reprises sous chaque diapositive.";
    info.title = "Le squelette sera ensuite rangé dans " + etat.depot + "/Archiver. Terminez d'abord votre dernière phrase.";
    $(".boutons", d).before(info);
  }
  const r = f.resume || {};
  const det = [texteMesures(f.mesures)];
  if (r.pages) det.push(`${r.pages} pages`);
  $(".mesures", d).textContent = det.filter(Boolean).join(" · ");
  if (r.a_verifier) $(".a-verifier", d).textContent = `⚠ ${r.a_verifier} valeur(s) à vérifier dans la note`;
  if ((f.alertes || []).length) $(".alertes", d).appendChild(annonceDefaut(f));
  if ((f.deja_envoye || []).length) {
    const x = document.createElement("div");
    x.className = "deja-envoye";
    const t = f.deja_envoye[0];
    x.textContent = "Note existante : " + t.chemin.split("/").pop().replace(/\.md$/, "") + " (" + t.raison + ")";
    x.title = f.deja_envoye.map((e) => e.chemin + " — " + e.raison).join("\n");
    $(".boutons", d).before(x);
    d.classList.add("doublon");
    // Pastille orange « Déjà dans Obsidian » à la place de « Prête à envoyer » ; « Écarter » devient le bouton principal.
    const pastille = $(".tete-carte .pastille", d);
    pastille.textContent = "Déjà dans Obsidian";
    pastille.className = "pastille deja";
    const ec = $(".ecarter", d), env = $(".envoyer", d);
    ec.textContent = "Écarter (déjà envoyée)";
    ec.className = "principal ecarter";
    env.classList.remove("principal");
    env.textContent = "Envoyer quand même";
    $(".boutons", d).prepend(ec);
  }
  blocResume(d, f);
  const btn = $(".envoyer", d), st = $(".statut", d), sans = $(".envoyer-sans", d);
  const enCours = f.contenu_etat === "en_cours";
  sans.hidden = !enCours;
  const verifier = () => {
    const incomplet = !$(".nom", d).value.trim() || !sel.value;
    btn.disabled = incomplet || enCours;
    sans.disabled = incomplet;
  };
  $(".nom", d).oninput = verifier; sel.onchange = verifier; verifier();
  const envoyer = async (sansResume, forcer) => {
    btn.disabled = true; sans.disabled = true;
    poserStatut(st, "Placement…");
    const msg = { action: "placer", id: f.id, nom: $(".nom", d).value.trim(), cours: sel.value };
    if (forcer) msg.forcer = true;
    if (sansResume) msg.sans_resume = true;
    else if (f.contenu_etat === "pret") {
      const date = $(".res-date", d).value.trim(), sea = $(".res-seance", d).value.trim();
      if (sea && !/^[0-9]{1,4}$/.test(sea)) { poserStatut(st, "Séance : un nombre de 1 à 4 chiffres attendu.", "err"); verifier(); return; }
      if (date && !FORMAT_DATE.test(date)) { poserStatut(st, "Date de la séance : format JJ.MM.AAAA attendu.", "err"); verifier(); return; }
      msg.etiquettes = etiquettesSaisies(d);
    }
    const rep = await relais(msg);
    if (!rep.ok && rep.doublon) {                // même document déjà dans le vault : on demande avant d'en faire un deuxième
      poserStatut(st, "");
      verifier();
      if (confirm("Cette note est " + rep.refus + ".\n\nL'envoyer quand même (deuxième note) ?")) envoyer(sansResume, true);
      return;
    }
    if (rep.ok) {
      const rem = (rep.fiche.remarques_placement || []).join(" ; ");
      poserStatut(st, "Placée dans " + rep.fiche.chemin_vault + (rem ? " — " + rem : ""), "ok");
      setTimeout(() => charger(true), 2500);
    } else {
      poserStatut(st, rep.refus || rep.erreur, "err");
      verifier();
    }
  };
  btn.onclick = () => envoyer(false, false);
  sans.onclick = () => envoyer(true, false);
  $(".apercu", d).onclick = () => relais({ action: "ouvrir", id: f.id, quoi: "note" });
  $(".ecarter", d).onclick = async () => {
    if (!confirm("Écarter cette note ? Elle reste dans le dossier d'arrivée, rien n'est supprimé.")) return;
    await relais({ action: "ecarter", id: f.id });
    charger(true);
  };
  return d;
}

function texteEstimation(f, ecoule) {
  const e = f.estimation || {};
  if (!e.total_s) {
    return `Temps estimé disponible après ${e.minimum || 3} conversions de ce type (${e.references || 0} pour l'instant).`;
  }
  const reste = e.total_s - ecoule;
  const base = `d'après ${e.references} conversions`;
  if (reste <= 0) return `Plus long que d'habitude (prévu : ${duree(e.total_s)}, ${base}).`;
  const min = Math.max(1, Math.round(reste / 60));
  return `Reste environ ${min} min (${base}).`;
}

function carteEnCours(f) {
  const d = document.createElement("div");
  d.className = "carte";
  d.innerHTML = `<div class="ligne tete-carte"><span class="pastille">En conversion</span><span class="titre"></span><span class="boutons"></span></div>
    <progress max="100"></progress>
    <div class="ligne-prog"><span class="etape"></span><span class="pct"></span></div>`;
  $(".titre", d).textContent = (f.titre || f.nom_fichier || f.url || f.id).replace(/\.pdf$/i, "");
  $(".titre", d).title = f.titre || f.nom_fichier || f.url || "";
  const p = f.progression || { pct: 3, etape: "En attente de démarrage" };
  $("progress", d).value = p.pct;
  $(".etape", d).textContent = p.etape;
  const debut = f.debut_conversion || f.recu_le;
  const ecoule = debut ? Math.round((Date.now() - new Date(debut)) / 1000) : 0;
  const e = f.estimation || {}, reste = e.total_s ? e.total_s - ecoule : null;
  $(".pct", d).textContent = p.pct + " %" + (reste == null ? "" : reste > 0 ? ` · ~${Math.max(1, Math.round(reste / 60))} min` : " · plus long que prévu");
  const quoi = f.pages ? ` · ${f.pages} pages${f.scan ? " scannées" : ""}` : "";
  d.title = "Écoulé : " + duree(ecoule) + quoi + "\n" + texteEstimation(f, ecoule);
  const b = document.createElement("button");
  b.textContent = "Dossier"; b.className = "discret petit-bouton";
  b.onclick = () => relais({ action: "ouvrir", id: f.id, quoi: "dossier" });
  $(".boutons", d).appendChild(b);
  const sq = f.squelette || {};
  if (sq.etat === "pret") d.appendChild(blocSquelette(f));
  else if (sq.etat === "place") {
    const s = document.createElement("div");
    s.className = "squelette";
    s.className = "squelette squelette-place";
    s.innerHTML = `<span class="petit">✍️ Squelette prêt : vos notes seront reprises.</span>`;
    s.title = sq.chemin_vault;
    const o = document.createElement("button"); o.textContent = "Ouvrir";
    o.onclick = () => relais({ action: "ouvrir", id: f.id, quoi: "squelette" });
    s.appendChild(o);
    d.appendChild(s);
  }
  return d;
}

function remplirCours(sel, choisi) {
  sel.innerHTML = `<option value="">— Choisir un cours —</option>`;
  for (const c of etat.cours) {
    const o = document.createElement("option");
    o.value = c; o.textContent = c;
    if (c === choisi) o.selected = true;
    sel.appendChild(o);
  }
}

function blocSquelette(f) {
  const s = document.createElement("div");
  s.className = "squelette";
  s.dataset.id = f.id;
  s.innerHTML = `<div class="petit">✍️ Prendre des notes maintenant : un squelette avec le titre de chaque ${((f.squelette.libelle || "Diapo")).toLowerCase()} est prêt.</div>
    <label>Nom<input class="nom" type="text"></label>
    <label>Cours<select class="cours"></select></label>
    <div class="boutons"><button class="principal placer-sq">Placer le squelette</button></div><div class="statut"></div>`;
  $(".nom", s).value = f.squelette.nom_propose || f.titre || "";
  remplirCours($(".cours", s), f.cours_propose);
  const btn = $(".placer-sq", s), st = $(".statut", s);
  const verifier = () => { btn.disabled = !$(".nom", s).value.trim() || !$(".cours", s).value; };
  $(".nom", s).oninput = verifier; $(".cours", s).onchange = verifier; verifier();
  btn.onclick = async () => {
    btn.disabled = true;
    poserStatut(st, "Placement du squelette…");
    const rep = await relais({ action: "placer_squelette", id: f.id, nom: $(".nom", s).value.trim(), cours: $(".cours", s).value });
    if (rep.ok) { poserStatut(st, "Squelette placé et ouvert dans Obsidian.", "ok"); setTimeout(() => charger(true), 1500); }
    else { poserStatut(st, rep.refus || rep.erreur, "err"); btn.disabled = false; }
  };
  return s;
}

function afficherActives(force) {
  const zone = $("#actives");
  if (!force) {                             // ne pas reconstruire sous les doigts de l'utilisateur
    const a = document.activeElement;
    const enSaisie = a && zone.contains(a) && /^(INPUT|SELECT|TEXTAREA)$/.test(a.tagName);
    const message = [...zone.querySelectorAll(".statut")].some(statutRetient);
    if (enSaisie || message) { rafraichirEnAttente = true; return; }   // reporté au prochain rafraîchissement
  }
  rafraichirEnAttente = false;
  const saisies = {};                       // garde ce que l'utilisateur a déjà tapé lors d'un rafraîchissement
  const CH = [".res-nature", ".res-seance", ".res-date", ".res-sujets"];
  zone.querySelectorAll(".note[data-id]").forEach((c) => (saisies[c.dataset.id] = { nom: $(".nom", c).value, cours: $(".cours", c).value,
    res: CH.map((k) => { const e = $(k, c); return e ? e.value : null; }) }));
  const saisiesSq = {};
  zone.querySelectorAll(".squelette[data-id]").forEach((c) => (saisiesSq[c.dataset.id] = { nom: $(".nom", c).value, cours: $(".cours", c).value }));
  zone.innerHTML = "";
  const actives = etat.actives;
  $("#compte-actives").textContent = actives.length ? `(${actives.length})` : "";
  if (!actives.length) { zone.innerHTML = `<p class="vide">Aucune note en attente.</p>`; return; }
  // Deux groupes : ce qui se convertit encore (ou a échoué), puis ce qui est prêt à envoyer dans Obsidian.
  const prets = actives.filter((f) => f.etat === "prete"), autres = actives.filter((f) => f.etat !== "prete");
  const groupe = (texte, n) => { const h = document.createElement("h2"); h.textContent = `${texte} (${n})`; zone.appendChild(h); };
  let titrePrets = false;
  if (autres.length) groupe("En cours de conversion", autres.length);
  for (const f of [...autres, ...prets]) {
    if (f.etat === "prete" && !titrePrets) {
      groupe("Prêtes à envoyer dans Obsidian", prets.length); titrePrets = true;
    }
    if (f.etat === "prete") {
      const c = cartePrete(f);
      if (saisies[f.id]) { $(".nom", c).value = saisies[f.id].nom; $(".cours", c).value = saisies[f.id].cours; $(".nom", c).oninput();
        saisies[f.id].res.forEach((v, i) => { const e = $(CH[i], c); if (e && v != null) e.value = v; }); }
      zone.appendChild(c);
    }
    else if (f.etat === "erreur" || f.etat === "interrompue")
      zone.appendChild(carteSimple(f, f.etat === "interrompue" ? "Interrompue" : "Erreur", "err",
        f.etat === "interrompue" ? (f.erreur || "").replace(/^Conversion interrompue\s*:\s*/, "") : f.erreur || "", [
        ["Relancer", (ev) => relancer(f, ev.currentTarget)],
        ["Dossier", () => relais({ action: "ouvrir", id: f.id, quoi: "dossier" })],
        ["Écarter", async () => { await relais({ action: "ecarter", id: f.id }); charger(true); }, "discret"],
      ]));
    else {
      const c = carteEnCours(f);
      const s = $(".squelette[data-id]", c);
      if (s && saisiesSq[f.id]) { $(".nom", s).value = saisiesSq[f.id].nom; $(".cours", s).value = saisiesSq[f.id].cours; $(".nom", s).oninput(); }
      zone.appendChild(c);
    }
  }
}

/** Bas de la fenêtre : les derniers documents envoyés dans Obsidian, puis un accès à tout l'historique. */
const NB_DERNIERS = 3;
function afficherRecents() {
  const zone = $("#recents");
  zone.textContent = "";
  const placees = [...(etat.archive || [])].sort((a, b) => String(b.place_le || "").localeCompare(String(a.place_le || "")));
  const h = document.createElement("h2");
  h.textContent = "Derniers envoyés";
  zone.appendChild(h);
  const liste = document.createElement("div");
  liste.className = "carte derniers";
  zone.appendChild(liste);
  if (!placees.length) { const p = document.createElement("div"); p.className = "vide dernier"; p.textContent = "Rien d'envoyé pour l'instant."; liste.appendChild(p); }
  else {
    for (const f of placees.slice(0, NB_DERNIERS)) {
      const l = document.createElement("div");
      l.className = "dernier";
      const t = document.createElement("div");
      t.className = "dernier-texte";
      const nom = document.createElement("div"); nom.className = "dernier-nom"; nom.textContent = f.nom || f.titre || f.id;
      const sous = document.createElement("div"); sous.className = "petit"; sous.textContent = [f.cours, f.place_le ? dateCourte(f.place_le) : ""].filter(Boolean).join(" · ");
      t.append(nom, sous);
      const o = document.createElement("button"); o.className = "petit-bouton"; o.textContent = "Ouvrir";
      o.title = f.chemin_vault || "";
      o.onclick = () => relais({ action: "ouvrir", id: f.id, quoi: "note" });
      l.append(t, o);
      liste.appendChild(l);
    }
  }
  // Collé au bas du bloc : un clic ouvre tout l'historique.
  const b = document.createElement("button");
  b.className = "lien-historique";
  b.textContent = (placees.length ? `Voir tout l'historique (${placees.length} document${placees.length > 1 ? "s" : ""})` : "Voir l'historique") + " ›";
  b.onclick = () => montrerVue("archive");
  liste.appendChild(b);
}

async function relancer(f, bouton) {
  if (!confirm("Relancer la conversion de ce document ? Elle sera refaite depuis le début (et facturée à nouveau). L'essai précédent reste dans le dossier du document.")) return;
  if (bouton) bouton.disabled = true;           // pas de deuxième relance (deuxième facturation) pendant l'appel
  try {
    const rep = await relais({ action: "relancer", id: f.id });
    if (!rep.ok) alert(rep.refus || rep.erreur || "Relance impossible");
  } finally {
    if (bouton) bouton.disabled = false;
  }
  charger(true);
}

// ── Archive et signalements ──────────────────────────────────────

function formulaireSignalement(f, conteneur) {
  const form = $("#modele-signalement").content.firstElementChild.cloneNode(true);
  form.onsubmit = async (ev) => {
    ev.preventDefault();
    const rep = await relais({ action: "signaler", id: f.id, page: $(".page", form).value,
                               type_defaut: $(".type", form).value, texte: $(".texte", form).value });
    if (rep.ok) { poserStatut($(".statut", form), "Défaut enregistré (" + rep.nombre + " pour ce document).", "ok"); setTimeout(() => charger(true), 1500); }
    else poserStatut($(".statut", form), rep.refus || rep.erreur, "err");
  };
  $(".annuler", form).onclick = () => form.remove();
  conteneur.appendChild(form);
}

function afficherArchive() {
  const zone = $("#archive");
  const q = ($("#recherche").value || "").toLowerCase();
  zone.innerHTML = "";
  const liste = etat.archive.filter((f) => !q || `${f.nom} ${f.cours}`.toLowerCase().includes(q));
  if (!liste.length) { zone.innerHTML = `<p class="vide">Aucun document placé${q ? " pour cette recherche" : ""}.</p>`; return; }
  for (const f of liste) {
    const n = (f.signalements || []).length;
    const d = carteSimple({ ...f, titre: f.nom }, f.cours || "", "cours",
      `Placée le ${dateCourte(f.place_le)} · ${texteMesures(f.mesures)}${n ? ` · ${n} défaut(s) signalé(s)` : ""}`, []);
    const mr = f.mesures_resume;
    if (mr && mr.cout_usd != null) $(".petit", d).textContent += " · Résumé : " + Number(mr.cout_usd).toFixed(2) + " USD";
    const pr = f.plan_reconciliation;
    if (pr && pr.mesures && pr.mesures.cout_usd != null) $(".petit", d).textContent += " · Plan : " + Number(pr.mesures.cout_usd).toFixed(2) + " USD";
    else if (pr && pr.etat === "en_cours") $(".petit", d).textContent += " · Plan : en cours";
    else if (pr && pr.etat === "interrompue") $(".petit", d).textContent += " · Plan : interrompu";
    else if (pr && (pr.etat === "saute" || pr.etat === "erreur") && pr.raison) $(".petit", d).textContent += " · Plan : " + pr.raison;
    if (f.contenu_apres_placement) $(".petit", d).textContent += " · résumé arrivé après l'envoi";
    const b = $(".boutons", d);
    for (const [lib, quoi] of [["Ouvrir", "note"], ["Source", "source"]]) {
      const x = document.createElement("button"); x.textContent = lib;
      x.onclick = () => relais({ action: "ouvrir", id: f.id, quoi });
      b.appendChild(x);
    }
    const s = document.createElement("button"); s.textContent = "Signaler un défaut";
    s.onclick = () => { if (!$(".signalement", d)) formulaireSignalement(f, d); };
    b.appendChild(s);
    zone.appendChild(d);
  }
}

// ── Onglet Plan ──────────────────────────────────────────────────

function titreH3(texte) {
  const h = document.createElement("h3");
  h.textContent = texte;
  return h;
}

function statutPlan(slug, el, texte, type) {
  messagesPlan[slug] = { texte, type, le: Date.now() };
  poserStatut(el, texte, type);
}

function carteCoursPlan(c) {
  const d = $("#modele-cours-plan").content.firstElementChild.cloneNode(true);
  const st = $(".statut", d), b = c.bilan || {};
  const garde = messagesPlan[c.slug];
  if (garde && Date.now() - garde.le < DUREE_MESSAGE_PLAN) poserStatut(st, garde.texte, garde.type);
  $(".titre", d).textContent = "Suivi Moodle — " + c.cours_vault;
  $(".resume", d).textContent = (c.derniere_carte ? "Carte du " + dateCourte(c.derniere_carte) : "Pas encore de carte")
    + ` · ${b.recues || 0} reçues / ${b.total || 0} · ${(c.a_envoyer || []).length} à envoyer`;

  const diffs = c.differences_nouvelles || [];
  if (diffs.length) {
    const zone = $(".diffs", d);
    zone.appendChild(titreH3("Changements"));
    const ul = document.createElement("ul");
    for (const x of diffs.slice(0, 5)) {
      const li = document.createElement("li");
      li.className = "diff";
      li.textContent = x.libelle || x.detail || x.type;
      ul.appendChild(li);
    }
    if (diffs.length > 5) {
      const li = document.createElement("li");
      li.className = "diff petit";
      li.textContent = `… et ${diffs.length - 5} autres`;
      ul.appendChild(li);
    }
    zone.appendChild(ul);
  }

  // La liste « À envoyer » répétait la structure Moodle affichée juste au-dessus (lignes ○, un clic ouvre le document) :
  // elle n'est plus dessinée ; le nombre reste dans la ligne de résumé de la carte.
  const aEnvoyer = [];
  if (aEnvoyer.length) {
    const zone = $(".a-envoyer", d);
    zone.appendChild(titreH3("À envoyer"));
    const ul = document.createElement("ul");
    for (const r of aEnvoyer) {
      const li = document.createElement("li");
      const nom = document.createElement("span");
      nom.className = "nom-ress";
      nom.textContent = `${r.nom} — ${TYPES_RESSOURCE[r.type] || r.type || "Ressource"}${r.section ? " · " + r.section : ""}`;
      nom.title = nom.textContent;
      const ob = document.createElement("button");
      ob.textContent = "Ouvrir";
      ob.onclick = () => chrome.tabs.create({ url: r.url });
      li.append(nom, ob);
      ul.appendChild(li);
    }
    zone.appendChild(ul);
  }

  for (const r of c.ressemblances || []) {
    const bloc = document.createElement("div");
    bloc.className = "ressemblance";
    const l = document.createElement("div");
    l.className = "petit";
    l.textContent = `« ${r.nom} » ressemble à un document reçu :`;
    const sel = document.createElement("select");
    for (const k of r.candidats || []) {
      const o = document.createElement("option");
      o.value = k.id; o.textContent = k.nom;
      sel.appendChild(o);
    }
    const rb = document.createElement("button");
    rb.textContent = "Rattacher";
    rb.onclick = async () => {
      rb.disabled = true;
      statutPlan(c.slug, st, "Rattachement…");
      const rep = await relais({ action: "rattacher", slug: c.slug, cmid: r.cmid, id: sel.value });
      if (rep.ok) { statutPlan(c.slug, st, "Rattaché.", "ok"); chargerPlan(); }
      else { statutPlan(c.slug, st, rep.refus || rep.erreur, "err"); rb.disabled = false; }
    };
    bloc.append(l, sel, rb);
    $(".ressemblances", d).appendChild(bloc);
  }

  const mj = $(".mettre-a-jour", d);
  mj.disabled = !c.a_mettre_a_jour;
  mj.onclick = async () => {
    mj.disabled = true;
    statutPlan(c.slug, st, "Mise à jour…");
    const rep = await relais({ action: "mettre_a_jour", slug: c.slug });
    if (rep.ok) {
      statutPlan(c.slug, st, "Note mise à jour dans " + ((rep.chemins || [])[0] || "le vault"), "ok");
      relais({ action: "ouvrir", quoi: "plan", slug: c.slug });
      setTimeout(chargerPlan, 2500);
    } else {
      statutPlan(c.slug, st, rep.refus || rep.erreur, "err");
      mj.disabled = !c.a_mettre_a_jour;
    }
  };
  $(".ouvrir-note", d).onclick = async () => {
    const rep = await relais({ action: "ouvrir", quoi: "plan", slug: c.slug });
    if (!rep.ok) statutPlan(c.slug, st, rep.refus || rep.erreur, "err");
  };
  return d;
}

// Synonymes proposés par l'IA : réunis ou gardés séparés seulement sur décision de l'utilisateur.
function ligneNotionAReunir(p) {
  const li = document.createElement("div");
  li.className = "notion-a-reunir";
  const t = document.createElement("div");
  t.className = "texte-notion";
  t.textContent = `${p.nom_a} et ${p.nom_b}` + (p.indice ? ` (${p.indice})` : "");
  const boutons = document.createElement("div");
  boutons.className = "boutons-notion";
  const st = document.createElement("div");
  st.className = "statut";
  const decider = async (reunir, btns) => {
    btns.forEach((b) => { b.disabled = true; });
    poserStatut(st, reunir ? "Réunion…" : "Enregistrement…");
    const rep = await relais({ action: "concepts_decider", a: p.a, b: p.b, reunir });
    const remarques = Array.isArray(rep.remarques) ? rep.remarques.filter(Boolean) : [];
    if (rep.ok && remarques.length) {
      // Décision enregistrée, mais une note n'a pas pu être écrite : la ligne reste, avec la raison,
      // jusqu'au prochain chargement du plan.
      poserStatut(st, remarques.join(" ; "), "err");
    } else if (rep.ok) {
      chargerPlan();
    } else {
      poserStatut(st, rep.refus || rep.erreur, "err");
      if (String(rep.refus || "").includes("inconnue ou déjà traitée")) chargerPlan();
      else btns.forEach((b) => { b.disabled = false; });
    }
  };
  const btns = [];
  for (const [libelle, reunir] of [["Réunir", true], ["Garder séparées", false]]) {
    const b = document.createElement("button");
    b.textContent = libelle;
    b.onclick = () => decider(reunir, btns);
    btns.push(b);
    boutons.appendChild(b);
  }
  li.append(t, boutons, st);
  return li;
}

// Bloc « Plan du cours » : état du plan, propositions de l'IA à accepter ou refuser, et mise à jour si le cours n'a pas de carte.
function blocPlanCours(p, aCarte) {
  const d = document.createElement("div");
  d.className = "carte bloc-plan-cours";
  d.appendChild(titreH3("Plan du cours (parties et thèmes) — " + p.cours_vault));
  const msg = document.createElement("div");
  msg.className = "petit";
  msg.textContent = p.message || "";
  d.appendChild(msg);
  if (p.reconciliations_en_cours > 0) {
    const r = document.createElement("div");
    r.className = "petit";
    r.textContent = "Réconciliation en cours…";
    d.appendChild(r);
  }
  if (p.ancienne_note) {
    const a = document.createElement("div");
    a.className = "petit";
    a.textContent = "Ancienne note à supprimer : " + p.ancienne_note;
    d.appendChild(a);
  }
  const st = document.createElement("div");
  st.className = "statut";
  const garde = messagesDecision[p.slug];
  if (garde && Date.now() - garde.le < DUREE_MESSAGE_PLAN) poserStatut(st, garde.texte, garde.type);
  const dire = (texte, type) => { messagesDecision[p.slug] = { texte, type, le: Date.now() }; poserStatut(st, texte, type); };
  for (const pr of p.propositions || []) {
    const c = document.createElement("div");
    c.className = "proposition-plan";
    const t = document.createElement("div");
    const fort = document.createElement("strong");
    fort.textContent = pr.texte;
    t.appendChild(fort);
    c.appendChild(t);
    if (pr.justification) {
      const j = document.createElement("div");
      j.textContent = pr.justification;
      c.appendChild(j);
    }
    if (pr.extrait) {
      const e = document.createElement("div");
      e.className = "petit";
      e.textContent = "« " + pr.extrait + " »";
      c.appendChild(e);
    }
    const boutons = document.createElement("div");
    boutons.className = "boutons";
    const btns = [];
    (pr.choix || []).forEach((ch, i) => {
      const b = document.createElement("button");
      b.textContent = ch.libelle;
      if (i === 0) b.className = "principal";
      b.onclick = async () => {
        btns.forEach((x) => { x.disabled = true; });
        dire("Enregistrement…");
        const rep = await relais({ action: "plan_decider", slug: p.slug, pid: pr.pid, choix: ch.valeur });
        if (rep.ok) { dire(rep.texte || "Décision enregistrée.", "ok"); chargerPlan(); }
        else {
          dire(rep.refus || rep.erreur, "err");
          if (String(rep.refus || "").includes("inconnue ou déjà traitée")) chargerPlan();
          else btns.forEach((x) => { x.disabled = false; });
        }
      };
      btns.push(b);
      boutons.appendChild(b);
    });
    c.appendChild(boutons);
    d.appendChild(c);
  }
  if (!aCarte && p.a_mettre_a_jour) {
    const mj = document.createElement("button");
    mj.className = "principal";
    mj.textContent = "Mettre à jour";
    mj.onclick = async () => {
      mj.disabled = true;
      dire("Mise à jour…");
      const rep = await relais({ action: "mettre_a_jour", slug: p.slug });
      if (rep.ok) {
        dire("Note mise à jour dans " + ((rep.chemins || [])[0] || "le vault"), "ok");
        relais({ action: "ouvrir", quoi: "plan", slug: p.slug });
        setTimeout(chargerPlan, 2500);
      } else { dire(rep.refus || rep.erreur, "err"); mj.disabled = false; }
    };
    const bs = document.createElement("div");
    bs.className = "boutons";
    bs.appendChild(mj);
    d.appendChild(bs);
  }
  d.appendChild(st);
  return d;
}

const MARQUES_ETAT = { placee: ["●", "dans le vault"], recue: ["◐", "reçue, pas encore placée"], a_envoyer: ["○", "à envoyer"], autre: ["·", "rien à convertir"] };

/** Pastille du tag d'une note du vault : une liste qui écrit le choix dans l'en-tête de la note (propriété nature). */
function pastilleNature(r) {
  const sel = document.createElement("select");
  sel.className = "tag-nature" + (r.nature ? " nature-" + r.nature : " sans-nature");
  sel.title = "Tag de la note (propriété « nature » dans Obsidian)";
  const choix = r.nature === "squelette" ? ["squelette", ...NATURES] : NATURES;
  if (!r.nature) { const o = document.createElement("option"); o.value = ""; o.textContent = "— tag —"; o.selected = true; sel.appendChild(o); }
  for (const n of choix) { const o = document.createElement("option"); o.value = n; o.textContent = LIBELLES_NATURE[n]; if (n === r.nature) o.selected = true; sel.appendChild(o); }
  sel.onchange = async () => {
    if (!sel.value) return;
    sel.disabled = true;
    const rep = await relais({ action: "changer_nature", chemin: r.chemin, nature: sel.value });
    if (!rep.ok) sel.title = rep.refus || rep.erreur || "Tag non enregistré";
    chargerPlan();
  };
  return sel;
}

/** Avancement : documents à convertir (tout sauf « rien à convertir ») et, parmi eux, ceux déjà dans le vault. */
function avancement(ressources) {
  const utiles = ressources.filter((r) => r.etat !== "autre");
  return { faits: utiles.filter((r) => r.etat === "placee").length, total: utiles.length };
}

/** Pastille « faits / total » : verte quand tout est dans le vault, orange s'il en manque, grise sans document. */
function compteur({ faits, total }, classe = "compteur") {
  const s = document.createElement("span");
  s.className = classe + (!total ? " vide" : faits === total ? " complet" : " incomplet");
  s.textContent = `${faits} / ${total}`;
  s.title = total ? `${faits} document(s) sur ${total} dans le vault` : "Aucun document à convertir";
  return s;
}

/** Structure Moodle d'un cours : en-tête avec l'avancement, puis les sections dans l'ordre, chaque ressource avec son
 *  état et son tag, clic = ouvrir dans Moodle. */
function blocStructure(c) {
  const d = document.createElement("div");
  d.className = "carte structure-moodle";
  const sections = c.structure || [];
  const legende = document.createElement("div");
  legende.className = "etiquette-structure";
  legende.textContent = "Structure Moodle";
  d.appendChild(legende);
  const tete = document.createElement("div");
  tete.className = "tete-cours";
  const nomCours = document.createElement("span");
  nomCours.className = "nom-cours";
  nomCours.textContent = c.cours_vault;
  tete.appendChild(nomCours);
  const tout = avancement(sections.flatMap((s) => s.ressources));
  if (sections.length) tete.appendChild(compteur(tout));
  d.appendChild(tete);
  if (sections.length) {
    const barre = document.createElement("div");
    barre.className = "barre-avancement";
    const plein = document.createElement("div");
    plein.style.width = (tout.total ? Math.round(100 * tout.faits / tout.total) : 0) + "%";
    barre.appendChild(plein);
    d.appendChild(barre);
  }
  if (!sections.length) {
    const p = document.createElement("div");
    p.className = "petit";
    p.textContent = "Structure indisponible : cliquez sur « Planifier ce cours » sur la page Moodle du cours.";
    d.appendChild(p);
    return d;
  }
  for (const s of sections) {
    const h = document.createElement("div");
    h.className = "section-moodle";
    const neufs = s.ressources.filter((r) => r.nouveau).length;
    const t = document.createElement("span");
    t.className = "titre-section";
    t.textContent = s.titre;
    h.appendChild(t);
    if (neufs) { const n = document.createElement("span"); n.className = "nouveau"; n.textContent = neufs + " new"; h.appendChild(n); }
    h.appendChild(compteur(avancement(s.ressources), "compteur-section"));
    d.appendChild(h);
    const ul = document.createElement("ul");
    for (const r of s.ressources) {
      const [signe, sens] = MARQUES_ETAT[r.etat] || MARQUES_ETAT.autre;
      const li = document.createElement("li");
      li.className = "ress-moodle etat-" + r.etat;
      const m = document.createElement("span");
      m.className = "marque point-" + r.etat;
      m.title = sens;
      m.setAttribute("aria-label", signe + " " + sens);
      const a = document.createElement("a");
      a.textContent = r.nom || "(sans nom)";
      a.className = "nom-ress";
      a.title = `${r.nom} — ${TYPES_RESSOURCE[r.type] || r.type || "Ressource"} · ${sens}`;
      if (r.url) { a.href = r.url; a.onclick = (e) => { e.preventDefault(); chrome.tabs.create({ url: r.url }); }; }
      li.append(m, a);
      if (r.nouveau) { const n = document.createElement("span"); n.className = "nouveau"; n.textContent = "new"; n.title = "Apparu à la dernière planification"; li.appendChild(n); }
      if (r.chemin) li.appendChild(pastilleNature(r));
      ul.appendChild(li);
    }
    d.appendChild(ul);
  }
  const leg = document.createElement("div");
  leg.className = "petit legende";
  for (const [etat, texte] of [["placee", "dans le vault"], ["recue", "reçue"], ["a_envoyer", "à envoyer"], ["autre", "rien à convertir"]]) {
    const i = document.createElement("span");
    i.className = "legende-item";
    const p = document.createElement("span");
    p.className = "marque point-" + etat;
    i.append(p, document.createTextNode(texte));
    leg.appendChild(i);
  }
  d.appendChild(leg);
  return d;
}

/** Tout ce qui concerne un cours : structure Moodle, carte du cours, plan du cours. */
function blocsDuCours(c, courant) {
  const suivi = carteCoursPlan(c);
  // Cours de la page : la structure dit déjà le cours et ce qui manque ; la carte de suivi ne garde que ses boutons,
  // les changements et les ressemblances.
  if (courant) suivi.classList.add("compacte");
  const blocs = [blocStructure(c), suivi];
  const p = plansCours.find((x) => x.slug === c.slug);
  if (p) blocs.push(blocPlanCours(p, true));
  return blocs;
}

function afficherPlan() {
  const zone = $("#plan");
  zone.textContent = "";
  const nProps = plansCours.reduce((t, p) => t + (p.propositions || []).length, 0);
  const n = planCours.filter((c) => c.a_mettre_a_jour).length + notionsAReunir.length + nProps;
  $("#onglet-plan").textContent = n ? `Plan de cours (${n})` : "Plan de cours";
  if (notionsAReunir.length) {
    const bloc = document.createElement("div");
    bloc.className = "carte notions-a-reunir";
    bloc.appendChild(titreH3("Notions à réunir"));
    for (const p of notionsAReunir) bloc.appendChild(ligneNotionAReunir(p));
    zone.appendChild(bloc);
  }
  if (!planCours.length && !plansCours.length) {
    const p = document.createElement("p");
    p.className = "vide";
    p.textContent = "Aucun cours cartographié pour l'instant.";
    zone.appendChild(p);
    return;
  }
  // Le cours de la page ouverte en haut, déplié ; les autres dessous, un bloc replié par cours.
  const courant = moodleIdPage ? planCours.find((c) => String((c.cours_moodle || {}).id) === moodleIdPage) : null;
  // Bouton du haut : un cours déjà planifié se met à jour, il ne se planifie pas une deuxième fois.
  $("#btn-planifier").textContent = courant ? "Mettre à jour le plan" : "Planifier ce cours";
  if (courant) for (const b of blocsDuCours(courant, true)) zone.appendChild(b);
  else if (pageMoodle) {
    const p = document.createElement("p");
    p.className = "petit";
    p.textContent = "Ce cours n'est pas encore planifié : cliquez sur « Planifier ce cours » ci-dessus.";
    zone.appendChild(p);
  }
  for (const c of planCours) {
    if (c === courant) continue;
    const det = document.createElement("details");
    det.className = "cours-replie";
    det.open = coursDeplies.has(c.slug);
    det.ontoggle = () => { if (det.open) coursDeplies.add(c.slug); else coursDeplies.delete(c.slug); };
    const sm = document.createElement("summary");
    const nom = document.createElement("span");
    nom.className = "nom-cours";
    nom.textContent = c.cours_vault;
    sm.appendChild(nom);
    if ((c.structure || []).length) sm.appendChild(compteur(avancement(c.structure.flatMap((s) => s.ressources))));
    else { const b = c.bilan || {}; const x = document.createElement("span"); x.className = "petit"; x.textContent = `${b.recues || 0} reçues / ${b.total || 0}`; sm.appendChild(x); }
    det.appendChild(sm);
    for (const bloc of blocsDuCours(c, false)) det.appendChild(bloc);
    zone.appendChild(det);
  }
  for (const p of plansCours) if (!planCours.some((c) => c.slug === p.slug)) zone.appendChild(blocPlanCours(p, false));
}

async function chargerPlan() {
  const rep = await relais({ action: "plan_etat" });
  if (!rep.ok) {
    const err = $("#erreur-relais");
    err.hidden = false;
    err.textContent = rep.erreur || rep.refus || "Plan indisponible";
    return;
  }
  planCours = rep.cours || [];
  plansCours = Array.isArray(rep.plans) ? rep.plans : [];
  notionsAReunir = Array.isArray(rep.notions_a_reunir) ? rep.notions_a_reunir : [];
  afficherPlan();
}

// ── Chargement ───────────────────────────────────────────────────

async function charger(force) {
  const rep = await relais({ action: "etat", archive_max: 60 });
  const err = $("#erreur-relais");
  if (!rep.ok) {
    err.hidden = false;
    err.textContent = (rep.erreur || "Erreur") + " — relancez l'installateur si le problème persiste.";
    $("#actives").innerHTML = "";
    return;
  }
  err.hidden = !(!rep.vault_ok);
  if (!rep.vault_ok) err.textContent = "Le vault configuré est introuvable : relancez l'installateur.";
  etat = rep;
  afficherActives(force === true);
  afficherArchive();
  afficherRecents();
  afficherDernierPlan();
  chrome.runtime.sendMessage({ cmd: "badge" });
}

function montrerVue(vue) {
  document.querySelectorAll(".onglet").forEach((x) => x.classList.toggle("actif", x.dataset.vue === vue));
  $("#vue-envoyer").hidden = vue !== "envoyer";
  $("#vue-archive").hidden = vue !== "archive";
  $("#vue-plan").hidden = vue !== "plan";
  if (vue === "plan") chargerPlan();
}
document.querySelectorAll(".onglet").forEach((o) => (o.onclick = () => montrerVue(o.dataset.vue)));
$("#btn-reglages").onclick = () => chrome.runtime.openOptionsPage();
$("#recherche").oninput = afficherArchive;

initPage().then(() => { afficherDernierEnvoi(); afficherDernierPlan(); });
charger();
chargerPlan();
// Le focus quitte la zone des notes : un rafraîchissement reporté pendant la saisie est fait tout de suite.
$("#actives").addEventListener("focusout", (ev) => {
  if (!rafraichirEnAttente || (ev.relatedTarget && $("#actives").contains(ev.relatedTarget))) return;
  setTimeout(() => { if (rafraichirEnAttente) afficherActives(); }, 0);
});
setInterval(() => { if (rafraichirEnAttente || etat.actives.some((f) => f.etat === "recu" || f.etat === "en_conversion" || (f.etat === "prete" && f.contenu_etat === "en_cours"))) charger(); }, 5000);
