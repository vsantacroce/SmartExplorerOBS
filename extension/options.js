// options.js — page Réglages : choix de la palette et de la forme du logo.
const $ = (s) => document.querySelector(s);

async function afficher() {
  const { logo } = await chrome.storage.local.get("logo");
  const choix = { ...LOGO_DEFAUT, ...(logo || {}) };
  const groupe = (zone, liste, cle, image) => {
    zone.textContent = "";
    for (const [id, libelle] of Object.entries(liste)) {
      const l = document.createElement("label");
      const i = document.createElement("input");
      i.type = "radio"; i.name = cle; i.value = id; i.checked = choix[cle] === id;
      i.onchange = async () => {
        choix[cle] = id;
        await chrome.storage.local.set({ logo: choix });
        $("#statut").textContent = "Logo changé.";
        afficher();
      };
      const img = document.createElement("img");
      img.src = image(id);
      img.alt = "";
      l.append(i, img, document.createTextNode(libelle));
      zone.appendChild(l);
    }
  };
  groupe($("#palettes"), LOGO_PALETTES, "palette", (id) => `icones/${id}-${choix.forme}-128.png`);
  groupe($("#formes"), LOGO_FORMES, "forme", (id) => `icones/${choix.palette}-${id}-128.png`);
}
afficher();
