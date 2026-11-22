"""Faux « claude -p » : lit la consigne sur stdin et produit une livraison comme le vrai skill."""
import json, os, struct, sys, zipfile, zlib

consigne = sys.stdin.read()
travail = os.getcwd()

def png(chemin):
    raw = b"".join(b"\x00" + b"\xff\x00\x00\xff" * 4 for _ in range(4))
    ch = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    data = b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", 4, 4, 8, 6, 0, 0, 0)) + ch(b"IDAT", zlib.compress(raw)) + ch(b"IEND", b"")
    open(chemin, "wb").write(data)

note = "Évaluation – Théorie partie 2"
md = f"""---
type: document
titre: "{note}"
date: "2026-11-17"
statut: "à traiter"
source: "cours.pdf"
---

# {note}

Texte recopié mot pour mot.

![[EVT_fig01_p01.png]]
*Figure 1 — Schéma*

![[doublon.png]]
"""
if "page web" in consigne:
    liv = os.path.join(travail, "livraison")
    att = os.path.join(liv, f"Attachments - {note}")
    os.makedirs(att)
    open(os.path.join(liv, note + ".md"), "w", encoding="utf-8").write(md)
    png(os.path.join(att, "EVT_fig01_p01.png")); png(os.path.join(att, "doublon.png"))
    json.dump({"titre": note, "images": 2}, open(os.path.join(travail, "resume.json"), "w", encoding="utf-8"))
else:
    w = os.path.join(travail, "livraison")
    os.makedirs(w)
    zp = os.path.join(w, note + ".zip")
    tmp = os.path.join(travail, "tmp.png"); png(tmp)
    with zipfile.ZipFile(zp, "w") as z:
        z.writestr(note + ".md", md)
        z.write(tmp, f"Attachments - {note}/EVT_fig01_p01.png")
        z.write(tmp, f"Attachments - {note}/doublon.png")
    json.dump({"rapport": 1}, open(os.path.join(w, "rapport.json"), "w"))
    json.dump({"zip": zp, "titre": note, "pages": 3, "a_verifier": 1, "alertes": []},
              open(os.path.join(travail, "resume.json"), "w", encoding="utf-8"), ensure_ascii=False)
print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "duration_ms": 1234, "num_turns": 7,
                  "result": "fait", "session_id": "test", "total_cost_usd": 0.4321,
                  "usage": {"input_tokens": 100, "output_tokens": 50, "cache_read_input_tokens": 900, "cache_creation_input_tokens": 10}}))
