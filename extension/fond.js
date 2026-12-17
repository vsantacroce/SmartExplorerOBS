// fond.js — travail en arrière-plan : capture de l'onglet, envoi au relais, badge.
// La capture tourne ici (et pas dans le menu) pour ne pas être coupée si le menu se ferme.

importScripts("logo.js");                       // palettes du logo (cheminsLogo)
const HOTE = "com.envoyer_obsidian.relais";
const MAX_IMAGE = 8 * 1024 * 1024;
const MAX_IMAGES_TOTAL = 40 * 1024 * 1024;

function relais(msg) {
  return new Promise((resolve) => {
    chrome.runtime.sendNativeMessage(HOTE, msg, (rep) => {
      if (chrome.runtime.lastError) resolve({ ok: false, erreur: "Relais injoignable : " + chrome.runtime.lastError.message });
      else resolve(rep || { ok: false, erreur: "réponse vide du relais" });
    });
  });
}

function enBase64(buffer) {
  const octets = new Uint8Array(buffer);
  let s = "";
  for (let i = 0; i < octets.length; i += 0x8000) s += String.fromCharCode.apply(null, octets.subarray(i, i + 0x8000));
  return btoa(s);
}

function extension(type, url) {
  const t = (type || "").toLowerCase();
  if (t.includes("png")) return "png";
  if (t.includes("jpeg") || t.includes("jpg")) return "jpg";
  if (t.includes("gif")) return "gif";
  if (t.includes("webp")) return "webp";
  if (t.includes("svg")) return "svg";
  const m = /\.(png|jpe?g|gif|webp|svg)(\?|#|$)/i.exec(url || "");
  return m ? m[1].toLowerCase().replace("jpeg", "jpg") : "png";
}

// ── Fonctions injectées dans la page ─────────────────────────────

async function pageTypeEtIndices() {
  const q = (s) => { const e = document.querySelector(s); return e ? e.innerText.trim().slice(0, 200) : null; };
  return {
    contentType: document.contentType,
    titre: document.title,
    url: location.href,
    indices: {
      fil_ariane: q(".breadcrumb, nav[aria-label*='readcrumb'], ol.breadcrumb"),
      cours_moodle: q(".page-header-headings h1, #page-header h1, .page-context-header"),
      site: (document.querySelector("meta[property='og:site_name']") || {}).content || null,
      titre_onglet: document.title,
    },
  };
}

async function pageCapturerPdf() {
  try {
    const r = await fetch(location.href, { credentials: "include" });
    if (!r.ok) return { ok: false, erreur: "HTTP " + r.status };
    const buf = new Uint8Array(await r.arrayBuffer());
    let s = "";
    for (let i = 0; i < buf.length; i += 0x8000) s += String.fromCharCode.apply(null, buf.subarray(i, i + 0x8000));
    return { ok: true, b64: btoa(s), taille: buf.length };
  } catch (e) {
    return { ok: false, erreur: String(e) };
  }
}

async function pageCapturerHtml(maxImage, maxTotal) {
  const enB64 = async (blob) => {
    const buf = new Uint8Array(await blob.arrayBuffer());
    let s = "";
    for (let i = 0; i < buf.length; i += 0x8000) s += String.fromCharCode.apply(null, buf.subarray(i, i + 0x8000));
    return btoa(s);
  };
  const ext = (type, url) => {
    const t = (type || "").toLowerCase();
    for (const [k, v] of [["png", "png"], ["jpeg", "jpg"], ["jpg", "jpg"], ["gif", "gif"], ["webp", "webp"], ["svg", "svg"]]) if (t.includes(k)) return v;
    const m = /\.(png|jpe?g|gif|webp|svg)(\?|#|$)/i.exec(url || "");
    return m ? m[1].toLowerCase().replace("jpeg", "jpg") : "png";
  };
  const clone = document.documentElement.cloneNode(true);
  const origines = Array.from(document.images);
  const copies = Array.from(clone.querySelectorAll("img"));
  const images = [], aRecuperer = [];
  let total = 0, n = 0;
  for (let i = 0; i < origines.length && i < copies.length; i++) {
    const img = origines[i], copie = copies[i];
    const src = img.currentSrc || img.src;
    copie.removeAttribute("srcset");
    if (!src || src.startsWith("data:") && src.length < 200 || img.naturalWidth < 40 || img.naturalHeight < 40) continue;
    n += 1;
    const base = "img" + String(n).padStart(2, "0");
    try {
      const r = await fetch(src, { credentials: "include" });
      const blob = await r.blob();
      if (!r.ok || blob.size > maxImage || total + blob.size > maxTotal) { copie.setAttribute("src", src); continue; }
      const nom = base + "." + ext(blob.type, src);
      images.push({ nom, donnees: await enB64(blob) });
      total += blob.size;
      copie.setAttribute("src", nom);
    } catch (e) {
      const nom = base + "." + ext("", src);
      aRecuperer.push({ nom, src });
      copie.setAttribute("src", nom);
    }
  }
  clone.querySelectorAll("script, noscript, iframe, link[rel='preload'], link[rel='prefetch']").forEach((e) => e.remove());
  clone.querySelectorAll("a[href]").forEach((a) => {
    try { a.setAttribute("href", new URL(a.getAttribute("href"), location.href).href); } catch (e) {}
  });
  return { ok: true, html: "<!doctype html>\n" + clone.outerHTML, images, aRecuperer, total };
}

// ── Envoi ────────────────────────────────────────────────────────

async function statut(etat, message) {
  await chrome.storage.local.set({ dernierEnvoi: { etat, message, le: Date.now() } });
}

async function executer(tabId, func, args = []) {
  const [res] = await chrome.scripting.executeScript({ target: { tabId }, func, args });
  return res ? res.result : null;
}

function nomDepuisUrl(url) {
  try {
    const u = new URL(url);
    const dernier = decodeURIComponent(u.pathname.split("/").filter(Boolean).pop() || "");
    return dernier || u.hostname;
  } catch (e) { return "document.pdf"; }
}

async function convertir(tab, forcer) {
  await statut("envoi", "Capture de la page…");
  let infos;
  try {
    infos = await executer(tab.id, pageTypeEtIndices);
  } catch (e) {
    infos = { contentType: "", titre: tab.title, url: tab.url, indices: { titre_onglet: tab.title } };
  }
  const url = infos.url || tab.url;
  const estPdf = (infos.contentType || "").includes("pdf") || /\.pdf(\?|#|$)/i.test(url);
  let msg;

  if (estPdf) {
    let cap = null;
    try { cap = await executer(tab.id, pageCapturerPdf); } catch (e) { cap = null; }
    if (!cap || !cap.ok) {                       // repli : téléchargement par l'extension
      try {
        const r = await fetch(url, { credentials: "include" });
        if (!r.ok) throw new Error("HTTP " + r.status);
        cap = { ok: true, b64: enBase64(await r.arrayBuffer()) };
      } catch (e) {
        const astuce = url.startsWith("file:") ? " — pour un fichier local, activez « Autoriser l'accès aux URL de fichier » dans brave://extensions." : "";
        await statut("erreur", "Impossible de récupérer le PDF : " + e.message + astuce);
        return;
      }
    }
    let nom = nomDepuisUrl(url);
    if (!/\.pdf$/i.test(nom)) nom += ".pdf";
    msg = { action: "envoyer", type: "pdf", nom_fichier: nom, donnees: cap.b64, titre: infos.titre, url, indices: infos.indices };
  } else {
    let cap;
    try { cap = await executer(tab.id, pageCapturerHtml, [MAX_IMAGE, MAX_IMAGES_TOTAL]); }
    catch (e) { await statut("erreur", "Cette page ne peut pas être capturée (" + e.message + ")."); return; }
    for (const r of cap.aRecuperer || []) {        // images d'un autre domaine : récupérées par l'extension
      try {
        const rep = await fetch(r.src, { credentials: "include" });
        const buf = await rep.arrayBuffer();
        if (rep.ok && buf.byteLength <= MAX_IMAGE) cap.images.push({ nom: r.nom, donnees: enBase64(buf) });
      } catch (e) { /* image ignorée */ }
    }
    msg = { action: "envoyer", type: "web", html: cap.html, images: cap.images, titre: infos.titre, url, indices: infos.indices };
  }

  const suivi = (await lireSuivi())[tab.id];
  if (suivi && (suivi.cmid || suivi.cours_id)) {
    msg.moodle = {};
    if (suivi.cmid) msg.moodle.cmid = String(suivi.cmid);
    if (suivi.cours_id) msg.moodle.cours_id = String(suivi.cours_id);
  }

  if (forcer) msg.forcer = true;
  await statut("envoi", "Envoi au relais…");
  const rep = await relais(msg);
  if (rep.ok) await statut("ok", "Envoyé. Conversion en cours (plusieurs minutes).");
  else if (rep.doublon) await statut("doublon", rep.refus);
  else await statut("erreur", rep.erreur || rep.refus || "échec de l'envoi");
  majBadge();
}

// ── Suivi des identifiants Moodle par onglet ─────────────────────
// Table { [tabId]: { cmid, type, cours_id, hote, le } } dans chrome.storage.session, clé « moodle ».
// onBeforeNavigate (et non onCommitted) : Moodle répond à mod/resource/view.php?id=X par une
// redirection vers pluginfile.php ; seul onBeforeNavigate voit l'adresse view.php.

async function lireSuivi() {
  try {
    const r = await chrome.storage.session.get("moodle");
    return r.moodle || {};
  } catch (e) { return {}; }
}

let chaineSuivi = Promise.resolve();

// Lecture-modification-écriture sérialisée ; modif(ancienne) retourne la nouvelle entrée ou null.
function majSuivi(tabId, modif) {
  chaineSuivi = chaineSuivi.then(async () => {
    try {
      const table = await lireSuivi();
      const nouvelle = modif(table[tabId]);
      if (nouvelle) table[tabId] = nouvelle; else delete table[tabId];
      await chrome.storage.session.set({ moodle: table });
    } catch (e) { console.warn("suivi Moodle :", e); }
  });
  return chaineSuivi;
}

function ecrireSuivi(tabId, entree) {
  return majSuivi(tabId, () => entree);
}

function suiviNavigation(tabId, url) {
  let u;
  try { u = new URL(url); } catch (e) { return majSuivi(tabId, () => null); }
  const chemin = u.pathname, requete = u.search;
  const mod = /\/mod\/(\w+)\/view\.php$/.exec(chemin) && /^\?(?:.*&)?id=(\d+)/.exec(requete);
  const cours = /\/course\/view\.php$/.test(chemin) && /^\?(?:.*&)?id=(\d+)/.exec(requete);
  // Invariant : une entrée n'existe que si la chaîne de navigation est restée sur le même hôte
  // et n'est passée que par course/view.php, mod/<type>/view.php ou pluginfile.php.
  // Toute autre page du même hôte (tableau de bord, calendrier…) ou tout autre hôte la supprime ;
  // cours_id ne peut donc venir que d'une page de cours de cette chaîne (sinon null).
  return majSuivi(tabId, (e) => {
    const le = Date.now();
    const memeChaine = e && e.hote === u.host;
    if (mod) {
      const type = /\/mod\/(\w+)\//.exec(chemin)[1];
      return { cmid: mod[1], type, cours_id: memeChaine ? (e.cours_id || null) : null, hote: u.host, le };
    }
    if (cours) return { cmid: null, type: null, cours_id: cours[1], hote: u.host, le };
    if (/\/pluginfile\.php/.test(chemin) && memeChaine) return e;
    return null;
  });
}

chrome.webNavigation.onBeforeNavigate.addListener((d) => {
  if (d.frameId === 0 && d.tabId >= 0) suiviNavigation(d.tabId, d.url);
});

chrome.tabs.onCreated.addListener((tab) => {
  if (tab.id < 0 || tab.openerTabId == null || tab.openerTabId < 0) return;
  chaineSuivi = chaineSuivi.then(async () => {
    try {
      const table = await lireSuivi();
      const op = table[tab.openerTabId];
      if (!op) return;
      const adresse = tab.pendingUrl || tab.url || "";
      if (/^https?:/i.test(adresse)) {
        let h = null;
        try { h = new URL(adresse).host; } catch (e) {}
        if (h !== op.hote) return;                       // autre hôte : pas de copie
      }
      const propre = table[tab.id];                      // onBeforeNavigate a pu passer avant
      if (!propre) table[tab.id] = { ...op, le: Date.now() };
      else if (propre.hote === op.hote && !propre.cours_id && op.cours_id) propre.cours_id = op.cours_id;
      else return;
      await chrome.storage.session.set({ moodle: table });
    } catch (e) { console.warn("suivi Moodle :", e); }
  });
});

chrome.tabs.onRemoved.addListener((tabId) => { if (tabId >= 0) ecrireSuivi(tabId, null); });

// Fonction injectée : fichiers d'une page « dossier » Moodle.
function pageListerDossier() {
  const vus = new Set(), res = [];
  for (const a of document.querySelectorAll('a[href*="pluginfile.php"]')) {
    let url;
    try { url = new URL(a.getAttribute("href"), location.href).href; } catch (e) { continue; }
    if (vus.has(url)) continue;
    vus.add(url);
    let nom = (a.textContent || "").trim();
    if (!nom) {
      try { nom = decodeURIComponent(new URL(url).pathname.split("/").filter(Boolean).pop() || ""); } catch (e) { nom = ""; }
    }
    res.push({ nom: nom || "fichier", url });
  }
  return res;
}

chrome.webNavigation.onCompleted.addListener(async (d) => {
  if (d.frameId !== 0 || d.tabId < 0 || !/\/mod\/folder\/view\.php/.test(d.url)) return;
  try {
    const e = (await lireSuivi())[d.tabId];
    if (!e || e.type !== "folder" || !e.cours_id) return;
    const fichiers = await executer(d.tabId, pageListerDossier);
    if (!fichiers || !fichiers.length) return;
    await relais({ action: "dossier_fichiers", moodle_id: String(e.cours_id), cmid: String(e.cmid), fichiers });
  } catch (err) { console.warn("dossier Moodle :", err); }
});

// ── Planifier : carte du cours Moodle ────────────────────────────

async function etatPlan(etat, message, reponse) {
  await chrome.storage.local.set({ dernierPlan: { etat, message, reponse: reponse || null, le: Date.now() } });
}

async function finPlan(rep) {
  if (rep.ok && rep.besoin_cours) {
    await etatPlan("besoin_cours", "Choisissez le cours du vault pour " + ((rep.cours_moodle && rep.cours_moodle.nom) || "ce cours Moodle") + ".", rep);
  } else if (rep.ok) {
    const n = rep.bilan.total, m = rep.differences_nouvelles.length;
    await etatPlan("ok", "Carte mise à jour : " + n + " ressources, " + m + " changements.", rep);
  } else {
    await etatPlan("erreur", rep.erreur || rep.refus || "échec de la planification", rep);
  }
}

async function planifier(tab) {
  await etatPlan("envoi", "Lecture de la page Moodle…");
  let html;
  try { html = await executer(tab.id, () => "<!doctype html>\n" + document.documentElement.outerHTML); }
  catch (e) { await etatPlan("erreur", "Cette page ne peut pas être lue (" + e.message + ")."); return; }
  await etatPlan("envoi", "Envoi au relais…");
  await finPlan(await relais({ action: "cartographier", html, url: tab.url, titre: tab.title }));
}

async function planifierConfirmer(moodleId, coursVault) {
  await etatPlan("envoi", "Envoi au relais…");
  await finPlan(await relais({ action: "cartographier", moodle_id: moodleId, cours_vault: coursVault }));
}

// ── Badge : nombre de notes prêtes ───────────────────────────────

async function majBadge() {
  const rep = await relais({ action: "etat", archive_max: 0 });
  if (!rep.ok) { chrome.action.setBadgeText({ text: "!" }); chrome.action.setBadgeBackgroundColor({ color: "#b91c1c" }); return; }
  const pretes = rep.actives.filter((f) => f.etat === "prete").length;
  const encours = rep.actives.filter((f) => f.etat === "en_conversion" || f.etat === "recu").length;
  chrome.action.setBadgeText({ text: pretes ? String(pretes) : encours ? "…" : "" });
  chrome.action.setBadgeBackgroundColor({ color: pretes ? "#15803d" : "#7c3aed" });
}

chrome.runtime.onInstalled.addListener(() => { chrome.alarms.create("badge", { periodInMinutes: 1 }); poserLogo(); });
chrome.runtime.onStartup.addListener(() => { chrome.alarms.create("badge", { periodInMinutes: 1 }); majBadge(); poserLogo(); });

// Logo choisi dans les Réglages (palette et forme) : posé au démarrage et dès qu'il change.
async function poserLogo() {
  const { logo } = await chrome.storage.local.get("logo");
  try { await chrome.action.setIcon({ path: cheminsLogo(logo) }); } catch (e) { /* icône absente : Brave garde la précédente */ }
}
chrome.storage.onChanged.addListener((ch, zone) => { if (zone === "local" && ch.logo) poserLogo(); });
poserLogo();
chrome.alarms.onAlarm.addListener((a) => { if (a.name === "badge") majBadge(); });


// ── Banc de cours (spec 2026-12-17-environnement-test-cours) ─────
// Boutons dans la page du cours (banc_page.js) → copie complète du cours, avec métadonnées Moodle, rangée par le relais.

function bancEtat(tabId, texte, confirmer) {
  chrome.tabs.sendMessage(tabId, { banc_etat: texte, banc_confirmer: confirmer === true }).catch(() => {});
}

function adresseBanc(origine, e) {
  if (e.type === "resource") return `${origine}/mod/resource/view.php?id=${e.cmid}&redirect=1`;
  if (e.type === "folder") return `${origine}/mod/folder/download_folder.php?id=${e.cmid}`;
  if (e.type === "page") return `${origine}/mod/page/view.php?id=${e.cmid}`;
  if (e.type === "book") return `${origine}/mod/book/tool/print/index.php?id=${e.cmid}`;
  return null;
}

function nomBanc(e, rep) {
  // L'adresse finale (pluginfile.php) porte le nom exact, encodé proprement : on la préfère à l'en-tête.
  if (/pluginfile\.php/.test(rep.url)) return nomDepuisUrl(rep.url.split("?")[0]);
  const dispo = rep.headers.get("content-disposition") || "";
  const etoile = /filename\*=UTF-8''([^;]+)/i.exec(dispo);
  if (etoile) return decodeURIComponent(etoile[1]);
  const simple = /filename="?([^";]+)"?/i.exec(dispo);
  if (simple) {               // octets UTF-8 lus comme Latin-1 par fetch : on les relit en UTF-8
    try { return decodeURIComponent(escape(simple[1])); } catch (err) { return simple[1]; }
  }
  if (e.type === "folder") return e.titre + ".zip";
  return e.titre + ".html";
}

async function bancCapturer(tabId, coursId) {
  bancEtat(tabId, "Lecture du cours…");
  const page = await executer(tabId, () => ({ html: document.documentElement.outerHTML, url: location.href }));
  const plan = await relais({ action: "banc_plan", html: page.html, url: page.url });
  if (!plan.ok) { bancEtat(tabId, "Erreur : " + (plan.erreur || "plan illisible")); return; }
  const origine = new URL(page.url).origin;
  const liste = plan.elements;
  let n = 0;
  for (const e of liste) {
    n += 1;
    const adresse = e.telechargeable ? adresseBanc(origine, e) : null;
    if (!adresse) {
      await relais({ action: "banc_element", copie: plan.copie, element: e, statut: "non_telechargeable" });
      continue;
    }
    bancEtat(tabId, `${n}/${liste.length} — ${e.titre}`);
    let msg = { action: "banc_element", copie: plan.copie, element: e, statut: "echec" };
    for (let essai = 0; essai < 2; essai++) {
      try {
        const rep = await fetch(adresse, { credentials: "include" });
        if (rep.ok && !/\/login\//.test(rep.url)) {
          msg = { ...msg, element: { ...e, nom_fichier: nomBanc(e, rep), url_fichier: rep.url },
                  donnees: enBase64(await rep.arrayBuffer()), statut: "telecharge" };
          break;
        }
      } catch (err) { /* nouvel essai, puis « echec » */ }
    }
    const r = await relais(msg);
    if (!r.ok) bancEtat(tabId, `Erreur sur « ${e.titre} » : ${r.erreur || "?"}`);
  }
  const fin = await relais({ action: "banc_fin", copie: plan.copie });
  const copies = (await chrome.storage.local.get("bancCopies")).bancCopies || {};
  copies[coursId || plan.cours.id] = plan.copie;
  await chrome.storage.local.set({ bancCopies: copies });
  const r = fin.resume || {};
  bancEtat(tabId, `Copie terminée : ${r.telecharges} téléchargés, ${r.non_telechargeables} non téléchargeables, ${r.echecs} échecs.\n${plan.copie}`);
}

// Mode débogage seulement : les boutons ne sont posés que si l'adresse du cours finit par #smx-banc (ouverte par Claude).
// Aucun script permanent dans les pages : rien n'est injecté sur une page de cours ordinaire.
// (Les filtres d'adresse de Brave ignorent la partie après « # » : on filtre la page, puis on lit le fragment ici.)
function bancPoser(d) {
  if (d.frameId === 0 && /#smx-banc$/.test(d.url))
    chrome.scripting.executeScript({ target: { tabId: d.tabId }, files: ["banc_page.js"] }).catch(() => {});
}
const FILTRE_BANC = { url: [{ hostEquals: "moodle.unil.ch", pathEquals: "/course/view.php" }] };
chrome.webNavigation.onCompleted.addListener(bancPoser, FILTRE_BANC);
chrome.webNavigation.onReferenceFragmentUpdated.addListener(bancPoser, FILTRE_BANC);

async function bancCopie(coursId) {
  return ((await chrome.storage.local.get("bancCopies")).bancCopies || {})[coursId];
}

async function bancEstimer(tabId, coursId) {
  const copie = await bancCopie(coursId);
  if (!copie) { bancEtat(tabId, "Aucune copie de ce cours : télécharger d'abord."); return; }
  const r = await relais({ action: "banc_convertir", copie });
  if (!r.ok) { bancEtat(tabId, "Erreur : " + (r.erreur || "?")); return; }
  bancEtat(tabId, `${r.n} documents à convertir, environ ${r.cout_moyen} $ chacun : ~${r.total} $ au total.`, true);
}

async function bancConvertir(tabId, coursId) {
  const copie = await bancCopie(coursId);
  const r = await relais({ action: "banc_convertir", copie, confirmer: true });
  bancEtat(tabId, r.ok ? `Conversion lancée en mode test (${r.n} documents, 3 à la fois). Suivi : conversion.log dans la copie.`
                       : "Erreur : " + (r.erreur || "?"));
}

chrome.runtime.onMessage.addListener((m, _exp, repondre) => {
  if (m.cmd === "convertir") {
    chrome.tabs.get(m.tabId).then((tab) => convertir(tab, m.forcer === true)).catch((e) => statut("erreur", String(e)));
    repondre({ ok: true });
  } else if (m.cmd === "planifier") {
    chrome.tabs.get(m.tabId).then((tab) => planifier(tab)).catch((e) => etatPlan("erreur", String(e)));
    repondre({ ok: true });
  } else if (m.cmd === "planifier_confirmer") {
    planifierConfirmer(m.moodle_id, m.cours_vault).catch((e) => etatPlan("erreur", String(e)));
    repondre({ ok: true });
  } else if (m.cmd === "banc_capturer" || m.cmd === "banc_estimer" || m.cmd === "banc_convertir") {
    const tabId = _exp.tab && _exp.tab.id;
    const f = { banc_capturer: bancCapturer, banc_estimer: bancEstimer, banc_convertir: bancConvertir }[m.cmd];
    if (tabId) f(tabId, m.coursId).catch((e) => bancEtat(tabId, "Erreur : " + e));
    repondre({ ok: true });
  } else if (m.cmd === "badge") {
    majBadge();
    repondre({ ok: true });
  }
  return false;
});
