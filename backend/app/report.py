"""PDF report built in memory with ReportLab."""
import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .actions import LABELS

MAX_FEATURE_ROWS = 80


def _short(text, limit=30) -> str:
    text = str(text)
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _table(rows, widths=None):
    table = Table(rows, colWidths=widths, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f2937")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#d1d5db")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f9fafb")]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    return table


def build_pdf(payload: dict) -> bytes:
    styles = getSampleStyleSheet()
    body, h2 = styles["BodyText"], styles["Heading2"]
    a, base = payload["analysis"], payload["baseline"]
    story = [
        Paragraph("DataSentry quality report", styles["Title"]),
        Paragraph(
            f"File: {escape(payload['filename'])} &nbsp;|&nbsp; Version: v{payload['version']}"
            f" &nbsp;|&nbsp; Target: {escape(a['target'] or 'none')}", body),
        Spacer(1, 6 * mm),
        Paragraph("Summary", h2),
        _table([
            ["", "Original (v0)", f"Current (v{payload['version']})"],
            ["Quality score", base["quality_score"], a["quality_score"]],
            ["Rows", base["rows"], a["rows"]],
            ["Columns", base["columns"], a["columns"]],
            *[[name.replace("_ratio", "").capitalize() + " %",
               f"{base['metrics'][name] * 100:.1f}", f"{a['metrics'][name] * 100:.1f}"]
              for name in a["metrics"]],
        ]),
        Spacer(1, 6 * mm),
        Paragraph("Features", h2),
    ]

    rows = [["Feature", "Type", "Missing %", "Unique", "Label", "Notes"]]
    for f in a["features"][:MAX_FEATURE_ROWS]:
        rows.append([
            _short(f["name"], 24), f["kind"], f["missing_pct"], f["unique"], f["label"],
            Paragraph(escape("; ".join(f["reasons"]) or "-"), body),
        ])
    story.append(_table(rows, [38 * mm, 20 * mm, 18 * mm, 16 * mm, 26 * mm, 52 * mm]))
    if len(a["features"]) > MAX_FEATURE_ROWS:
        story.append(Paragraph(f"Showing the first {MAX_FEATURE_ROWS} of {len(a['features'])} features.", body))

    story += [Spacer(1, 6 * mm), Paragraph("Open recommendations", h2)]
    if a["recommendations"]:
        rows = [["Feature", "Issue", "Suggested action", "Impact"]]
        for r in a["recommendations"]:
            rows.append([_short(r["feature"] or "(dataset)", 24), Paragraph(escape(r["issue"]), body),
                         LABELS[r["action"]], r["impact"]])
        story.append(_table(rows, [38 * mm, 66 * mm, 48 * mm, 18 * mm]))
    else:
        story.append(Paragraph("None. The dataset has no open issues.", body))

    story += [Spacer(1, 6 * mm), Paragraph("History", h2)]
    rows = [["Version", "Change", "Rows", "Columns", "When (UTC)"]]
    for v in payload["history"]:
        rows.append([f"v{v['version']}", Paragraph(escape(v["description"]), body),
                     v["rows"], v["columns"], v["timestamp"][:19].replace("T", " ")])
    story.append(_table(rows, [16 * mm, 86 * mm, 18 * mm, 18 * mm, 32 * mm]))

    buffer = io.BytesIO()
    SimpleDocTemplate(buffer, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                      topMargin=16 * mm, bottomMargin=16 * mm,
                      title="DataSentry quality report").build(story)
    return buffer.getvalue()
