"""Faux « claude -p » en mode diapositive : note avec « ## Diapo N — titre », image et texte."""
import json, os, struct, sys, zipfile, zlib
sys.stdin.read()
travail = os.getcwd()
raw = b"".join(b"\x00" + b"\x00\x80\xff\xff" * 4 for _ in range(4))
ch = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
png = b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", 4, 4, 8, 6, 0, 0, 0)) + ch(b"IDAT", zlib.compress(raw)) + ch(b"IEND", b"")
note = "Fusion - Théorie (complet)"
md = """---
type: document
titre: "Fusion - Théorie"
statut: "à traiter"
---

# Fusion - Théorie

## Diapo 1 — Introduction

![[FT_fig01_p01.png]]

- Objectifs du cours

## Diapo 2 — Les modes de fusion

![[FT_fig02_p02.png]]

- Fusion par absorption
- Fusion par combinaison

## Diapo 3 — Conclusion

![[FT_fig03_p03.png]]

Fin.
"""
w = os.path.join(travail, "livraison"); os.makedirs(w)
zp = os.path.join(w, note + ".zip")
with zipfile.ZipFile(zp, "w") as z:
    z.writestr(note + ".md", md)
    for i in (1, 2, 3):
        z.writestr(f"Attachments - {note}/FT_fig0{i}_p0{i}.png", png)
json.dump({"zip": zp, "titre": note, "pages": 3, "alertes": []}, open(os.path.join(travail, "resume.json"), "w", encoding="utf-8"))
print(json.dumps({"type": "result", "is_error": False, "duration_ms": 900, "num_turns": 3, "total_cost_usd": 0.2, "usage": {}}))
