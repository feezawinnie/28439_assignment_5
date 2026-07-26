"""Generate REPORT.pdf from REPORT.md (simple text layout)."""

from pathlib import Path
from fpdf import FPDF

ROOT = Path(__file__).resolve().parent
TEXT = (ROOT / "REPORT.md").read_text(encoding="utf-8")


def clean(s: str) -> str:
    replacements = {
        "\u2014": "-",
        "\u2013": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "-",
        "\u2192": "->",
        "\u00a0": " ",
    }
    for old, new in replacements.items():
        s = s.replace(old, new)
    return s.encode("latin-1", "replace").decode("latin-1")


class PDF(FPDF):
    def footer(self):
        self.set_y(-12)
        self.set_font("Helvetica", "I", 8)
        self.cell(0, 8, f"Page {self.page_no()}", align="C")


pdf = PDF(format="A4")
pdf.set_margins(15, 15, 15)
pdf.set_auto_page_break(auto=True, margin=15)
pdf.add_page()
usable = pdf.epw

for raw in TEXT.splitlines():
    line = clean(raw)
    if line.startswith("# "):
        pdf.set_font("Helvetica", "B", 15)
        pdf.multi_cell(usable, 7, line[2:])
        pdf.ln(2)
    elif line.startswith("## "):
        pdf.ln(2)
        pdf.set_font("Helvetica", "B", 12)
        pdf.multi_cell(usable, 6, line[3:])
        pdf.ln(1)
    elif line.startswith("### "):
        pdf.set_font("Helvetica", "B", 11)
        pdf.multi_cell(usable, 5, line[4:])
    elif line.startswith("```"):
        continue
    elif line.startswith("|"):
        pdf.set_font("Courier", size=7)
        pdf.multi_cell(usable, 3.5, line)
    elif line.strip() == "---":
        pdf.ln(1)
    elif line.strip() == "":
        pdf.ln(1.5)
    elif line.startswith(">"):
        pdf.set_font("Helvetica", "I", 10)
        pdf.multi_cell(usable, 5, line[1:].strip())
    else:
        pdf.set_font("Helvetica", size=10)
        pdf.multi_cell(usable, 5, line)

out = ROOT / "REPORT.pdf"
pdf.output(out)
print(f"wrote {out} ({out.stat().st_size} bytes)")
