"""Render the English summary as a clean PDF (reportlab, fully local)."""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable, Paragraph, SimpleDocTemplate, Spacer,
)

INK = colors.HexColor("#1f2933")
MUTED = colors.HexColor("#6b7684")
ACCENT = colors.HexColor("#b4541f")

STYLES = {
    "title": ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=20,
                            textColor=INK, spaceAfter=2 * mm),
    "meta": ParagraphStyle("meta", fontName="Helvetica", fontSize=9.5,
                           textColor=MUTED, spaceAfter=1 * mm),
    "h2": ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=13,
                         textColor=ACCENT, spaceBefore=6 * mm, spaceAfter=2 * mm),
    "body": ParagraphStyle("body", fontName="Helvetica", fontSize=10.5,
                           textColor=INK, leading=15, spaceAfter=2.2 * mm),
    "footer": ParagraphStyle("footer", fontName="Helvetica-Oblique", fontSize=8.5,
                             textColor=MUTED),
}

_BOLD = re.compile(r"\*\*(.+?)\*\*")
_ITAL = re.compile(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)")


def _md_inline(text: str) -> str:
    """Minimal markdown → reportlab inline markup (bold/italics only)."""
    text = (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
    text = _BOLD.sub(r"<b>\1</b>", text)
    text = _ITAL.sub(r"<i>\1</i>", text)
    return text


def write_summary_pdf(
    out_path: Path,
    summary_markdown: str,
    title: str,
    participants: str,
    call_time: datetime,
    duration_sec: float | None,
) -> Path:
    doc = SimpleDocTemplate(
        str(out_path), pagesize=A4,
        leftMargin=20 * mm, rightMargin=20 * mm,
        topMargin=18 * mm, bottomMargin=18 * mm,
        title=title, author="Sambhashana",
    )
    story = [
        Paragraph(_md_inline(title), STYLES["title"]),
        Paragraph(f"Participants: {_md_inline(participants)}", STYLES["meta"]),
        Paragraph(
            f"Call date: {call_time.strftime('%d %B %Y, %I:%M %p')}"
            + (f" · Duration: {_fmt_duration(duration_sec)}" if duration_sec else ""),
            STYLES["meta"],
        ),
        Paragraph("Original language: Telugu · Summary: English", STYLES["meta"]),
        HRFlowable(width="100%", thickness=0.8, color=ACCENT, spaceAfter=4 * mm),
    ]

    for raw_line in summary_markdown.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("## "):
            story.append(Paragraph(_md_inline(line[3:]), STYLES["h2"]))
        elif line.startswith("# "):
            story.append(Paragraph(_md_inline(line[2:]), STYLES["h2"]))
        elif line.startswith(("- ", "* ")):
            story.append(Paragraph("•  " + _md_inline(line[2:]), STYLES["body"]))
        else:
            story.append(Paragraph(_md_inline(line), STYLES["body"]))

    story += [
        Spacer(1, 8 * mm),
        HRFlowable(width="100%", thickness=0.4, color=MUTED),
        Spacer(1, 2 * mm),
        Paragraph(
            "Generated locally by Sambhashana. The full Telugu transcript is "
            "stored alongside this PDF as a .txt file.",
            STYLES["footer"],
        ),
    ]
    doc.build(story)
    return out_path


def _fmt_duration(sec: float) -> str:
    m, s = divmod(int(sec), 60)
    if m >= 60:
        h, m = divmod(m, 60)
        return f"{h}h {m}m"
    return f"{m}m {s:02d}s"
