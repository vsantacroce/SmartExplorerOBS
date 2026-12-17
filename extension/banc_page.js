// banc_page.js — boutons du banc de cours dans la page course/view.php (spec 2026-12-17-environnement-test-cours).
// Posé par fond.js seulement en mode débogage (adresse du cours avec #smx-banc). Le travail se fait dans fond.js.
(() => {
  if (document.getElementById("smx-banc")) return;
  const boite = document.createElement("div");
  boite.id = "smx-banc";
  boite.style.cssText = "position:fixed;right:16px;bottom:16px;z-index:99999;background:#fff;border:1px solid #888;" +
    "border-radius:8px;padding:10px 12px;font:13px system-ui,sans-serif;box-shadow:0 2px 8px rgba(0,0,0,.2);max-width:340px";
  const titre = document.createElement("div");
  titre.textContent = "Banc de cours (SmartExplorer)";
  titre.style.cssText = "font-weight:600;margin-bottom:6px";
  const bouton = (id, texte) => {
    const b = document.createElement("button");
    b.id = id; b.type = "button"; b.textContent = texte;
    b.style.cssText = "display:block;width:100%;margin:4px 0;padding:6px;cursor:pointer";
    return b;
  };
  const capturer = bouton("smx-banc-capturer", "Télécharger le cours pour le banc");
  const convertir = bouton("smx-banc-convertir", "Convertir la copie (mode test)");
  const confirmer = bouton("smx-banc-confirmer", "Confirmer la conversion");
  confirmer.hidden = true;
  const etat = document.createElement("div");
  etat.id = "smx-banc-etat";
  etat.style.cssText = "margin-top:6px;white-space:pre-wrap";
  boite.append(titre, capturer, convertir, confirmer, etat);
  document.body.appendChild(boite);

  const coursId = (location.search.match(/[?&]id=(\d+)/) || [])[1];
  const envoyer = (cmd) => chrome.runtime.sendMessage({ cmd, coursId });
  capturer.onclick = () => { etat.textContent = "Lecture du cours…"; confirmer.hidden = true; envoyer("banc_capturer"); };
  convertir.onclick = () => { etat.textContent = "Estimation…"; envoyer("banc_estimer"); };
  confirmer.onclick = () => { confirmer.hidden = true; etat.textContent = "Lancement…"; envoyer("banc_convertir"); };
  chrome.runtime.onMessage.addListener((m) => {
    if (typeof m.banc_etat === "string") etat.textContent = m.banc_etat;
    if (m.banc_confirmer === true) confirmer.hidden = false;
  });
})();
