"""把 docs/plan/remaining-plan.md 渲染成 Word。

用法：
    <bundled-python> scripts/build_plan_docx.py

支持的最小 Markdown 子集：
    # / ## / ### 标题、> 引用、- 无序列表、1. 有序列表、
    表格、``` 代码块、**粗体**、`行内代码`、空行分段。
"""

from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

SRC = Path("docs/plan/remaining-plan.md")
OUT = Path("AI安全代码与工程能力_30天训练计划_重写版.docx")

FONT = "Microsoft YaHei"
MONO = "Consolas"
ACCENT_HEX = "1F3A5F"
ACCENT = RGBColor(0x1F, 0x3A, 0x5F)
MUTED = RGBColor(0x55, 0x5B, 0x66)
LIGHT_HEX = "DCE3EC"
CODE_HEX = "F4F6F8"

BODY = 9.9
TABLE_SIZE = 8.6

INLINE = re.compile(r"(\*\*.+?\*\*|`[^`]+`)")


def _cn(run, name: str = FONT) -> None:
    run.font.name = name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)


def _shade_paragraph(paragraph, fill: str) -> None:
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    paragraph._p.get_or_add_pPr().append(shd)


def _shade_cell(cell, fill: str) -> None:
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    cell._tc.get_or_add_tcPr().append(shd)


def _border_bottom(paragraph, color: str = LIGHT_HEX, size: int = 6) -> None:
    borders = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(size))
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), color)
    borders.append(bottom)
    paragraph._p.get_or_add_pPr().append(borders)


def _inline(paragraph, text: str, size: float, color: RGBColor | None = None) -> None:
    """写一行内联文本，处理 **粗体** 与 `代码`。"""
    for chunk in INLINE.split(text):
        if not chunk:
            continue
        if chunk.startswith("**") and chunk.endswith("**") and len(chunk) > 4:
            run = paragraph.add_run(chunk[2:-2])
            _cn(run)
            run.font.size = Pt(size)
            run.bold = True
        elif chunk.startswith("`") and chunk.endswith("`") and len(chunk) > 2:
            run = paragraph.add_run(chunk[1:-1])
            _cn(run, MONO)
            run.font.size = Pt(size - 0.8)
            run.font.color.rgb = RGBColor(0x8B, 0x2E, 0x4A)
        else:
            run = paragraph.add_run(chunk)
            _cn(run)
            run.font.size = Pt(size)
        if color is not None and not (chunk.startswith("`") and chunk.endswith("`")):
            run.font.color.rgb = color


def title(document: Document, text: str) -> None:
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(8)
    _shade_paragraph(paragraph, ACCENT_HEX)
    run = paragraph.add_run(text)
    _cn(run)
    run.font.size = Pt(15)
    run.bold = True
    run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)


def section(document: Document, text: str) -> None:
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(10)
    paragraph.paragraph_format.space_after = Pt(4)
    paragraph.paragraph_format.keep_with_next = True
    _border_bottom(paragraph)
    run = paragraph.add_run("● ")
    _cn(run)
    run.font.size = Pt(9)
    run.font.color.rgb = ACCENT
    run = paragraph.add_run(text)
    _cn(run)
    run.font.size = Pt(12.5)
    run.bold = True
    run.font.color.rgb = ACCENT


def subsection(document: Document, text: str) -> None:
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(7)
    paragraph.paragraph_format.space_after = Pt(2)
    paragraph.paragraph_format.keep_with_next = True
    _inline(paragraph, text, 10.5, ACCENT)
    for run in paragraph.runs:
        run.bold = True


def paragraph(document: Document, text: str) -> None:
    p = document.add_paragraph()
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.22
    _inline(p, text, BODY)


def quote(document: Document, text: str) -> None:
    p = document.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.5)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.2
    _inline(p, text, BODY - 0.5, MUTED)
    for run in p.runs:
        run.italic = True


def bullet(document: Document, text: str, *, numbered: bool) -> None:
    p = document.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.75)
    p.paragraph_format.first_line_indent = Cm(-0.45)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing = 1.2
    marker = "" if numbered else "· "
    if marker:
        run = p.add_run(marker)
        _cn(run)
        run.font.size = Pt(BODY)
        run.font.color.rgb = ACCENT
    _inline(p, text, BODY)


def code_block(document: Document, text: str) -> None:
    p = document.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.3)
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(5)
    p.paragraph_format.line_spacing = 1.05
    _shade_paragraph(p, CODE_HEX)
    for index, line in enumerate(text.splitlines()):
        if index:
            p.add_run().add_break()
        run = p.add_run(line if line else " ")
        _cn(run, MONO)
        run.font.size = Pt(8.6)


def table(document: Document, rows: list[list[str]]) -> None:
    if not rows:
        return
    columns = max(len(row) for row in rows)
    table_obj = document.add_table(rows=len(rows), cols=columns)
    table_obj.style = "Table Grid"
    table_obj.autofit = True

    for row_index, row in enumerate(rows):
        for column_index in range(columns):
            cell = table_obj.cell(row_index, column_index)
            cell.paragraphs[0].paragraph_format.space_after = Pt(1)
            cell.paragraphs[0].paragraph_format.line_spacing = 1.1
            value = row[column_index] if column_index < len(row) else ""
            if row_index == 0:
                _shade_cell(cell, ACCENT_HEX)
                _inline(cell.paragraphs[0], value, TABLE_SIZE, None)
                for run in cell.paragraphs[0].runs:
                    run.bold = True
                    run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
            else:
                _inline(cell.paragraphs[0], value, TABLE_SIZE)
    document.add_paragraph().paragraph_format.space_after = Pt(0)


def setup(document: Document) -> None:
    style = document.styles["Normal"]
    style.font.name = FONT
    style.font.size = Pt(BODY)
    style.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    style.paragraph_format.space_after = Pt(3)

    for section_obj in document.sections:
        section_obj.page_width = Cm(21.0)
        section_obj.page_height = Cm(29.7)
        section_obj.top_margin = Cm(1.4)
        section_obj.bottom_margin = Cm(1.4)
        section_obj.left_margin = Cm(2.0)
        section_obj.right_margin = Cm(2.0)


def build() -> None:
    lines = SRC.read_text(encoding="utf-8").splitlines()
    document = Document()
    setup(document)

    index = 0
    total = len(lines)
    while index < total:
        line = lines[index]
        stripped = line.strip()

        if not stripped or stripped == "---":
            index += 1
            continue

        if stripped.startswith("```"):
            index += 1
            block: list[str] = []
            while index < total and not lines[index].strip().startswith("```"):
                block.append(lines[index])
                index += 1
            index += 1
            code_block(document, "\n".join(block))
            continue

        if stripped.startswith("|"):
            rows: list[list[str]] = []
            while index < total and lines[index].strip().startswith("|"):
                cells = [c.strip() for c in lines[index].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", cell) for cell in cells):
                    rows.append(cells)
                index += 1
            table(document, rows)
            continue

        if stripped.startswith("# "):
            title(document, stripped[2:])
        elif stripped.startswith("## "):
            section(document, stripped[3:])
        elif stripped.startswith("### "):
            subsection(document, stripped[4:])
        elif stripped.startswith("> "):
            quote(document, stripped[2:])
        elif stripped.startswith("- "):
            bullet(document, stripped[2:], numbered=False)
        elif re.match(r"^\d+\.\s", stripped):
            bullet(document, stripped, numbered=True)
        else:
            paragraph(document, stripped)
        index += 1

    document.save(OUT)
    print(f"已生成: {OUT.resolve()}")
    print(f"段落数: {len(document.paragraphs)}　表格数: {len(document.tables)}")


if __name__ == "__main__":
    build()
