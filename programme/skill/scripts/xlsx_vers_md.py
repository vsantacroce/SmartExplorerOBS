import openpyxl, sys, os, datetime, re

def fmt(v):
    if v is None: return ""
    if isinstance(v, float):
        if abs(v - round(v)) < 1e-9: return f"{int(round(v)):,}".replace(",", "'")
        return f"{v:,.2f}".replace(",", "'")
    if isinstance(v, int): return f"{v:,}".replace(",", "'")
    if isinstance(v, (datetime.date, datetime.datetime)): return v.strftime("%d.%m.%Y")
    return str(v).replace("|", "\\|").replace("\n", "<br>").strip()

def main(src, dest, titre):
    wb = openpyxl.load_workbook(src, data_only=True)
    out = ["---", "type: document", f'titre: "{titre}"',
           f"date: {datetime.date.today().isoformat()}", "status: à traiter",
           f"source: {os.path.basename(src)}", "---", "", f"# {titre}", ""]
    for ws in wb.worksheets:
        lignes = []
        for row in ws.iter_rows(values_only=True):
            cells = [fmt(v) for v in row]
            while cells and cells[-1] == "":
                cells.pop()
            lignes.append(cells)
        while lignes and not any(lignes[-1]):
            lignes.pop()
        out.append(f"## {ws.title}")
        out.append("")
        if not any(any(l) for l in lignes):
            out += ["*(feuille vide)*", ""]
            continue
        n = max(len(l) for l in lignes)
        out.append("| " + " | ".join([""] * n) + " |")
        out.append("|" + "---|" * n)
        for l in lignes:
            l = l + [""] * (n - len(l))
            out.append("| " + " | ".join(l) + " |")
        out.append("")
    open(dest, "w", encoding="utf-8").write("\n".join(out))
    print(dest, sum(len(ws['A']) for ws in wb.worksheets))

main(*sys.argv[1:4])
