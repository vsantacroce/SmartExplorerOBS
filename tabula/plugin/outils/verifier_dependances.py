#!/usr/bin/env python3
# ─ Outil : verifier_dependances
# Rôle : confronter les imports réels de src/ aux règles d'ARCHITECTURE.md ; échouer si le code et la carte divergent.
# Entrées : src/**/*.ts + le bloc JSON « Règles de dépendance » d'ARCHITECTURE.md. · Sorties : code 0 (conforme) ou 1 (violations listées).
# Invations vérifiées : couches autorisées ; option→option interdit (sauf registre) ; en-tête standard (« Rôle : ») présent sur chaque module.
import json
import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
SRC = RACINE / "src"


def regles_depuis_architecture() -> dict:
    texte = (RACINE / "ARCHITECTURE.md").read_text(encoding="utf-8")
    m = re.search(r"```json\n(.*?)\n```", texte, re.S)
    if not m:
        print("ARCHITECTURE.md : bloc JSON des règles introuvable."); sys.exit(1)
    return json.loads(m.group(1))


def couche_de(chemin: str, couches: dict) -> str | None:
    for nom, c in couches.items():
        for motif in c["fichiers"]:
            if motif.endswith("/*"):
                if chemin.startswith(motif[:-1]):
                    return nom
            elif chemin == motif:
                return nom
    return None


def imports_de(fichier: Path) -> list[str]:
    s = fichier.read_text(encoding="utf-8")
    return re.findall(r"""(?:from|import)\s+['"]([^'"]+)['"]""", s)


def resoudre(fichier: Path, imp: str) -> str | None:
    """Chemin src/... d'un import relatif ; None pour un paquet externe."""
    if not imp.startswith("."):
        return None
    base = (fichier.parent / imp).resolve()
    for cand in (base.with_suffix(".ts"), base / "index.ts", base):
        try:
            rel = cand.relative_to(RACINE)
        except ValueError:
            return None
        if cand.suffix == ".ts" or cand.is_dir():
            return str(rel).replace("\\", "/")
    return None


def main() -> int:
    regles = regles_depuis_architecture()
    couches = regles["couches"]
    erreurs: list[str] = []
    fichiers = sorted(p for p in SRC.rglob("*.ts") if "generated" not in p.parts)

    for f in fichiers:
        rel = str(f.relative_to(RACINE)).replace("\\", "/")
        contenu = f.read_text(encoding="utf-8")
        if "// Rôle :" not in contenu:
            erreurs.append(f"{rel} : en-tête standard manquant (// Rôle : …).")
        couche = couche_de(rel, couches)
        if couche is None:
            erreurs.append(f"{rel} : fichier hors carte — ajoute-le à ARCHITECTURE.md.")
            continue
        autorise = set(couches[couche]["autorise"])
        est_registre = rel == "src/options/registre.ts"
        for imp in imports_de(f):
            cible = resoudre(f, imp)
            if cible is None:
                continue  # paquet externe (obsidian, codemirror…) : hors carte
            if cible.startswith("src/generated/"):
                if "generated" not in autorise and couche != "charte":
                    erreurs.append(f"{rel} → {cible} : seuls charte.ts lit generated/.")
                continue
            ccible = couche_de(cible, couches)
            if ccible is None:
                erreurs.append(f"{rel} → {cible} : cible hors carte.")
                continue
            # Interdit dur : option → option (sauf le registre).
            if couche == "options" and ccible == "options" and not est_registre:
                erreurs.append(f"{rel} → {cible} : une option n'importe jamais une autre option.")
                continue
            if ccible not in autorise and ccible != couche:
                erreurs.append(f"{rel} ({couche}) → {cible} ({ccible}) : flèche non autorisée par ARCHITECTURE.md.")

    if erreurs:
        print(f"✗ {len(erreurs)} violation(s) :")
        for e in erreurs:
            print("  -", e)
        return 1
    print(f"✓ dépendances conformes à ARCHITECTURE.md ({len(fichiers)} fichiers vérifiés).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
