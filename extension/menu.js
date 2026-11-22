// menu.js — le menu sous l'icône : envoyer la page, valider les notes prêtes, archive et signalements.

const HOTE = "com.envoyer_obsidian.relais";
const $ = (s, r = document) => r.querySelector(s);
let etat = { cours: [], actives: [], archive: [] };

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
  $("#btn-convertir").onclick = async () => {
    $("#btn-convertir").disabled = true;
    poserStatut($("#statut-envoi"), "Capture en cours…");
    chrome.runtime.sendMessage({ cmd: "convertir", tabId: tab.id });
  };
}

async function afficherDernierEnvoi() {
  const { dernierEnvoi } = await chrome.storage.local.get("dernierEnvoi");
  if (!dernierEnvoi || Date.now() - dernierEnvoi.le > 10 * 60 * 1000) return;
  const type = dernierEnvoi.etat === "erreur" ? "err" : dernierEnvoi.etat === "ok" ? "ok" : "";
  poserStatut($("#statut-envoi"), dernierEnvoi.message, type);
  if (dernierEnvoi.etat === "envoi") $("#btn-convertir").disabled = true;
  else if ($("#page-type").textContent !== "Non capturable") $("#btn-convertir").disabled = false;
}

chrome.storage.onChanged.addListener((ch) => {
  if (ch.dernierEnvoi) { afficherDernierEnvoi(); if (ch.dernierEnvoi.newValue.etat !== "envoi") charger(); }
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

function cartePrete(f) {
  const d = $("#modele-prete").content.firstElementChild.cloneNode(true);
  d.dataset.id = f.id;
  $(".date", d).textContent = "Reçue le " + dateCourte(f.recu_le);
  const sq = f.squelette || {};
  const avecNotes = sq.etat === "place";
  $(".nom", d).value = (avecNotes && sq.nom) || f.nom_propose || f.titre || "";
  const sel = $(".cours", d);
  remplirCours(sel, (avecNotes && sq.cours) || f.cours_propose);
  if (avecNotes) {
    $(".envoyer", d).textContent = "Envoyer avec mes notes";
    const info = document.createElement("div");
    info.className = "petit";
    info.textContent = "Vos notes du squelette seront reprises sous chaque diapositive, puis le squelette sera rangé dans "
      + etat.depot + "/Archiver. Terminez d'abord votre dernière phrase.";
    $(".mesures", d).before(info);
  }
  const r = f.resume || {};
  const det = [texteMesures(f.mesures)];
  if (r.pages) det.push(`${r.pages} pages`);
  if (r.a_verifier) det.push(`${r.a_verifier} valeur(s) ⚠ à vérifier`);
  $(".mesures", d).textContent = det.filter(Boolean).join(" · ");
  if ((f.alertes || []).length) $(".alertes", d).textContent = "🔔 Défaut connu : " + f.alertes.join(" ; ");
  const btn = $(".envoyer", d), st = $(".statut", d);
  const verifier = () => { btn.disabled = !$(".nom", d).value.trim() || !sel.value; };
  $(".nom", d).oninput = verifier; sel.onchange = verifier; verifier();
  btn.onclick = async () => {
    btn.disabled = true;
    poserStatut(st, "Placement…");
    const rep = await relais({ action: "placer", id: f.id, nom: $(".nom", d).value.trim(), cours: sel.value });
    if (rep.ok) {
      const rem = (rep.fiche.remarques_placement || []).join(" ; ");
      poserStatut(st, "Placée dans " + rep.fiche.chemin_vault + (rem ? " — " + rem : ""), "ok");
      setTimeout(charger, 2500);
    } else {
      poserStatut(st, rep.refus || rep.erreur, "err");
      btn.disabled = false;
    }
  };
  $(".apercu", d).onclick = () => relais({ action: "ouvrir", id: f.id, quoi: "note" });
  $(".ecarter", d).onclick = async () => {
    if (!confirm("Écarter cette note ? Elle reste dans le dossier d'arrivée, rien n'est supprimé.")) return;
    await relais({ action: "ecarter", id: f.id });
    charger();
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
  d.innerHTML = `<div class="ligne"><span class="pastille">En conversion</span><span class="titre"></span></div>
    <progress max="100"></progress>
    <div class="ligne-prog"><span class="etape"></span><span class="pct"></span></div>
    <div class="petit temps"></div><div class="petit estim"></div><div class="boutons"></div>`;
  $(".titre", d).textContent = f.titre || f.nom_fichier || f.url || f.id;
  const p = f.progression || { pct: 3, etape: "En attente de démarrage" };
  $("progress", d).value = p.pct;
  $(".etape", d).textContent = p.etape;
  $(".pct", d).textContent = p.pct + " %";
  const debut = f.debut_conversion || f.recu_le;
  const ecoule = debut ? Math.round((Date.now() - new Date(debut)) / 1000) : 0;
  const quoi = f.pages ? ` · ${f.pages} pages${f.scan ? " scannées" : ""}` : "";
  $(".temps", d).textContent = "Écoulé : " + duree(ecoule) + quoi;
  $(".estim", d).textContent = texteEstimation(f, ecoule);
  const b = document.createElement("button");
  b.textContent = "Dossier"; b.className = "discret";
  b.onclick = () => relais({ action: "ouvrir", id: f.id, quoi: "dossier" });
  $(".boutons", d).appendChild(b);
  const sq = f.squelette || {};
  if (sq.etat === "pret") d.appendChild(blocSquelette(f));
  else if (sq.etat === "place") {
    const s = document.createElement("div");
    s.className = "squelette";
    s.innerHTML = `<div class="petit">✍️ Squelette dans <b></b> : prenez vos notes, elles seront reprises dans la note complète.</div>`;
    $("b", s).textContent = sq.chemin_vault;
    const o = document.createElement("button"); o.textContent = "Ouvrir le squelette";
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
    if (rep.ok) { poserStatut(st, "Squelette placé et ouvert dans Obsidian.", "ok"); setTimeout(charger, 1500); }
    else { poserStatut(st, rep.refus || rep.erreur, "err"); btn.disabled = false; }
  };
  return s;
}

function afficherActives() {
  const zone = $("#actives");
  const saisies = {};                       // garde ce que Vincent a déjà tapé lors d'un rafraîchissement
  zone.querySelectorAll(".note[data-id]").forEach((c) => (saisies[c.dataset.id] = { nom: $(".nom", c).value, cours: $(".cours", c).value }));
  const saisiesSq = {};
  zone.querySelectorAll(".squelette[data-id]").forEach((c) => (saisiesSq[c.dataset.id] = { nom: $(".nom", c).value, cours: $(".cours", c).value }));
  zone.innerHTML = "";
  const actives = etat.actives;
  $("#compte-actives").textContent = actives.length ? `(${actives.length})` : "";
  if (!actives.length) { zone.innerHTML = `<p class="vide">Aucune note en attente.</p>`; return; }
  for (const f of actives) {
    if (f.etat === "prete") {
      const c = cartePrete(f);
      if (saisies[f.id]) { $(".nom", c).value = saisies[f.id].nom; $(".cours", c).value = saisies[f.id].cours; $(".nom", c).oninput(); }
      zone.appendChild(c);
    }
    else if (f.etat === "erreur")
      zone.appendChild(carteSimple(f, "Erreur", "err", f.erreur || "", [
        ["Dossier", () => relais({ action: "ouvrir", id: f.id, quoi: "dossier" })],
        ["Écarter", async () => { await relais({ action: "ecarter", id: f.id }); charger(); }, "discret"],
      ]));
    else {
      const c = carteEnCours(f);
      const s = $(".squelette[data-id]", c);
      if (s && saisiesSq[f.id]) { $(".nom", s).value = saisiesSq[f.id].nom; $(".cours", s).value = saisiesSq[f.id].cours; $(".nom", s).oninput(); }
      zone.appendChild(c);
    }
  }
}

// ── Archive et signalements ──────────────────────────────────────

function formulaireSignalement(f, conteneur) {
  const form = $("#modele-signalement").content.firstElementChild.cloneNode(true);
  form.onsubmit = async (ev) => {
    ev.preventDefault();
    const rep = await relais({ action: "signaler", id: f.id, page: $(".page", form).value,
                               type_defaut: $(".type", form).value, texte: $(".texte", form).value });
    if (rep.ok) { poserStatut($(".statut", form), "Défaut enregistré (" + rep.nombre + " pour ce document).", "ok"); setTimeout(charger, 1500); }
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

// ── Chargement ───────────────────────────────────────────────────

async function charger() {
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
  afficherActives();
  afficherArchive();
  chrome.runtime.sendMessage({ cmd: "badge" });
}

document.querySelectorAll(".onglet").forEach((o) => (o.onclick = () => {
  document.querySelectorAll(".onglet").forEach((x) => x.classList.toggle("actif", x === o));
  $("#vue-envoyer").hidden = o.dataset.vue !== "envoyer";
  $("#vue-archive").hidden = o.dataset.vue !== "archive";
}));
$("#recherche").oninput = afficherArchive;

initPage().then(afficherDernierEnvoi);
charger();
setInterval(() => { if (etat.actives.some((f) => f.etat !== "prete" && f.etat !== "erreur")) charger(); }, 5000);
