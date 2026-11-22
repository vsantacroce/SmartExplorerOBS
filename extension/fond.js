// fond.js — travail en arrière-plan : capture de l'onglet, envoi au relais, badge.
// La capture tourne ici (et pas dans le menu) pour ne pas être coupée si le menu se ferme.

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

async function convertir(tab) {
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

  await statut("envoi", "Envoi au relais…");
  const rep = await relais(msg);
  if (rep.ok) await statut("ok", "Envoyé. Conversion en cours (plusieurs minutes).");
  else await statut("erreur", rep.erreur || rep.refus || "échec de l'envoi");
  majBadge();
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

chrome.runtime.onInstalled.addListener(() => chrome.alarms.create("badge", { periodInMinutes: 1 }));
chrome.runtime.onStartup.addListener(() => { chrome.alarms.create("badge", { periodInMinutes: 1 }); majBadge(); });
chrome.alarms.onAlarm.addListener((a) => { if (a.name === "badge") majBadge(); });

chrome.runtime.onMessage.addListener((m, _exp, repondre) => {
  if (m.cmd === "convertir") {
    chrome.tabs.get(m.tabId).then((tab) => convertir(tab)).catch((e) => statut("erreur", String(e)));
    repondre({ ok: true });
  } else if (m.cmd === "badge") {
    majBadge();
    repondre({ ok: true });
  }
  return false;
});
