"""atelier.py — met de côté les documents qui posent problème, pour les essais et les réparations futurs.

Pour chaque document gardé, un dossier <atelier>/<id>/ (l'id est celui de la fiche) :
    rapport.md     ce qui ne va pas, en clair : défauts connus, valeurs à vérifier, signalements, remarques
    fiche.json     copie de la fiche au moment où le document est gardé
    source/        copie du document reçu (PDF, page web…)
    note/          copie de la note convertie et de ses images, telle que sortie du convertisseur
et un index <atelier>/index.json : une entrée par document (id, titre, cours, raisons, dates, statut).

Un document est gardé :
  - à la fin d'une conversion qui annonce un défaut connu (convertir.py) ;
  - quand l'utilisateur signale un défaut (relais, action « signaler ») ;
  - quand on ouvre son rapport depuis la fenêtre (relais, action « ouvrir », quoi = « atelier »).
Garder une deuxième fois met à jour le rapport, la fiche et la note ; la source déjà copiée n'est pas recopiée.
Rien n'est jamais effacé ici, et le vault n'est jamais touché.

Dossier : réglage « atelier » de config.json, sinon <dossier d'arrivée>-Atelier, à côté du dossier d'arrivée.
"""
import json
import os
import shutil

import commun


def dossier_atelier(cfg):
    return cfg.get("atelier") or (cfg["arrivee"].rstrip("\\/") + "-Atelier")


def _liste(valeur):
    return [v for v in (valeur or []) if v] if isinstance(valeur, list) else ([valeur] if valeur else [])


def rapport(fiche, raisons):
    """Texte du rapport (Markdown), à lire par une personne : le problème d'abord, les détails ensuite."""
    r = fiche.get("resume") or {}
    titre = fiche.get("nom") or fiche.get("nom_propose") or fiche.get("titre") or fiche["id"]
    l = [f"# Rapport — {titre}", "",
         f"- Identifiant : `{fiche['id']}`",
         f"- Document : {fiche.get('titre') or fiche.get('nom_fichier') or ''}",
         f"- Adresse : {fiche.get('url') or '—'}",
         f"- Cours : {fiche.get('cours') or fiche.get('cours_propose') or '—'}",
         f"- Reçu le : {fiche.get('recu_le') or '—'} · converti le : {fiche.get('termine_le') or '—'}"
         + (f" · placé le : {fiche['place_le']}" if fiche.get("place_le") else ""),
         f"- Gardé pour : {', '.join(raisons) or '—'}", ""]
    alertes = _liste(fiche.get("alertes"))
    l += ["## Défauts connus", ""] + ([f"- {a}" for a in alertes] or ["Aucun."]) + [""]
    av = fiche.get("a_verifier") or r.get("a_verifier")
    l += ["## Valeurs à vérifier", "", f"{av} valeur(s) marquée(s) ⚠ dans la note." if av else "Aucune.", ""]
    sig = fiche.get("signalements") or []
    l += ["## Défauts signalés", ""]
    l += [f"- {s.get('le', '')} · page {s.get('page') or '?'} · {s.get('type', '')} · {s.get('statut', '')} : {s.get('texte', '')}"
          for s in sig] or ["Aucun."]
    l += ["", "## Remarques du convertisseur", "", str(r.get("remarques") or "Aucune."), "",
          "## Fichiers", "", "- `source/` : le document reçu", "- `note/` : la note convertie et ses images",
          "- `fiche.json` : la fiche complète", ""]
    return "\n".join(l)


def _copier_dossier(src, dst, ecraser):
    if not os.path.isdir(src) or (os.path.isdir(dst) and not ecraser):
        return
    shutil.copytree(src, dst, dirs_exist_ok=True)


def _maj_index(base, fiche, raisons):
    chemin = os.path.join(base, "index.json")
    try:
        with open(chemin, encoding="utf-8") as f:
            index = json.load(f)
    except (OSError, ValueError):
        index = []
    entree = next((e for e in index if e.get("id") == fiche["id"]), None)
    if entree is None:
        entree = {"id": fiche["id"], "garde_le": commun.maintenant(), "statut": "a_traiter", "raisons": []}
        index.append(entree)
    entree.update(titre=fiche.get("nom") or fiche.get("nom_propose") or fiche.get("titre"),
                  cours=fiche.get("cours") or fiche.get("cours_propose"), maj_le=commun.maintenant(),
                  defauts=len(_liste(fiche.get("alertes"))), signalements=len(fiche.get("signalements") or []))
    entree["raisons"] = sorted(set(entree.get("raisons", [])) | set(raisons))
    tmp = chemin + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=1)
    os.replace(tmp, chemin)


def garder(cfg, fiche, raison):
    """Met le document de la fiche de côté (voir l'en-tête). Retourne le dossier du document dans l'atelier."""
    base = dossier_atelier(cfg)
    d = os.path.join(base, fiche["id"])
    os.makedirs(d, exist_ok=True)
    raisons = sorted(set(_liste(fiche.get("atelier_raisons"))) | {raison})
    fiche["atelier"] = d
    fiche["atelier_raisons"] = raisons
    _copier_dossier(commun.dossier(cfg, fiche["id"], "source"), os.path.join(d, "source"), ecraser=False)
    _copier_dossier(commun.dossier(cfg, fiche["id"], "livraison"), os.path.join(d, "note"), ecraser=True)
    with open(os.path.join(d, "fiche.json"), "w", encoding="utf-8") as f:
        json.dump(fiche, f, ensure_ascii=False, indent=1)
    with open(os.path.join(d, "rapport.md"), "w", encoding="utf-8") as f:
        f.write(rapport(fiche, raisons))
    _maj_index(base, fiche, raisons)
    commun.journal(cfg, "atelier", f"{fiche['id']}\t{raison}\t{d}")
    return d
