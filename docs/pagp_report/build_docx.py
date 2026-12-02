# Builds the report as an editable Word document, following the layout of the RVCE EL report template.
import json
import os
import re
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

import content as C

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(HERE, "fig")
LOGO = os.path.join(HERE, "logo.png")
OUT = os.path.join(HERE, "PAGP_EL_Report_kvpi.docx")
ORANGE = RGBColor(0xE3, 0x6C, 0x0A)
BLUE = RGBColor(0x2F, 0x54, 0x96)
FONT = "Times New Roman"

doc = Document()


# ---------------- helpers ----------------
def set_font(run, size=None, bold=None, italic=None, color=None):
    run.font.name = FONT
    run._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    if size:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    if color is not None:
        run.font.color.rgb = color


def para(text="", size=12, bold=False, italic=False, align=None, color=None, space_after=6, space_before=0,
         line=1.5, style=None):
    p = doc.add_paragraph(style=style)
    if align is not None:
        p.alignment = align
    pf = p.paragraph_format
    pf.space_after = Pt(space_after)
    pf.space_before = Pt(space_before)
    pf.line_spacing = line
    if text:
        add_rich(p, text, size, bold, italic, color)
    return p


def add_rich(p, text, size=12, bold=False, italic=False, color=None):
    # **bold** and *italic*
    for part in re.split(r"(\*\*[^*]+\*\*|\*[^*]+\*)", text):
        if not part:
            continue
        if part.startswith("**"):
            r = p.add_run(part[2:-2]); set_font(r, size, True, italic, color)
        elif part.startswith("*"):
            r = p.add_run(part[1:-1]); set_font(r, size, bold, True, color)
        else:
            r = p.add_run(part); set_font(r, size, bold, italic, color)


def page_break():
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def border_bottom(p, color="2F5496", sz=12):
    pPr = p._p.get_or_add_pPr()
    b = OxmlElement("w:pBdr")
    e = OxmlElement("w:bottom")
    for k, v in (("w:val", "single"), ("w:sz", str(sz)), ("w:space", "1"), ("w:color", color)):
        e.set(qn(k), v)
    b.append(e)
    pPr.append(b)


def border_top(p, color="2F5496", sz=12):
    pPr = p._p.get_or_add_pPr()
    b = OxmlElement("w:pBdr")
    e = OxmlElement("w:top")
    for k, v in (("w:val", "single"), ("w:sz", str(sz)), ("w:space", "1"), ("w:color", color)):
        e.set(qn(k), v)
    b.append(e)
    pPr.append(b)


def field(p, instr, placeholder=""):
    r = p.add_run(); set_font(r, 12)
    f1 = OxmlElement("w:fldChar"); f1.set(qn("w:fldCharType"), "begin"); r._r.append(f1)
    r2 = p.add_run(); set_font(r2, 12)
    it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = instr; r2._r.append(it)
    r3 = p.add_run(); set_font(r3, 12)
    f2 = OxmlElement("w:fldChar"); f2.set(qn("w:fldCharType"), "separate"); r3._r.append(f2)
    r4 = p.add_run(placeholder); set_font(r4, 12)
    r5 = p.add_run(); set_font(r5, 12)
    f3 = OxmlElement("w:fldChar"); f3.set(qn("w:fldCharType"), "end"); r5._r.append(f3)


LISTS = json.load(open(os.path.join(HERE, "toc.json"), encoding="utf-8"))


def _fld(run, kind):
    f = OxmlElement("w:fldChar")
    f.set(qn("w:fldCharType"), kind)
    run._r.append(f)


def toc_field(instr, entries, plain=False):
    """A Word TOC field whose cached result already holds every entry and its page number (taken from the PDF build),
    so the list shows in any viewer. Word refreshes it on open (updateFields), which re-checks the page numbers."""
    for i, (lvl, text, pg) in enumerate(entries):
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.line_spacing = 1.15
        pf.space_after = Pt(3)
        pf.space_before = Pt(6 if (lvl == 1 and not plain) else 0)
        if plain:
            pf.left_indent = Inches(0.95)
            pf.first_line_indent = Inches(-0.95)
        elif lvl == 2:
            pf.left_indent = Inches(0.35)
        pf.tab_stops.add_tab_stop(Inches(6.5), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        if i == 0:
            _fld(p.add_run(), "begin")
            r = p.add_run()
            it = OxmlElement("w:instrText")
            it.set(qn("xml:space"), "preserve")
            it.text = instr
            r._r.append(it)
            _fld(p.add_run(), "separate")
        r = p.add_run(f"{text}\t{pg}")
        set_font(r, 12, bold=(lvl == 1 and not plain))
        if i == len(entries) - 1:
            _fld(p.add_run(), "end")


def page_border(section):
    sectPr = section._sectPr
    pb = OxmlElement("w:pgBorders")
    pb.set(qn("w:offsetFrom"), "page")
    for side in ("top", "left", "bottom", "right"):
        e = OxmlElement(f"w:{side}")
        for k, v in (("w:val", "double"), ("w:sz", "12"), ("w:space", "24"), ("w:color", "000000")):
            e.set(qn(k), v)
        pb.append(e)
    sectPr.append(pb)


def page_numbering(section, fmt, start=None):
    sectPr = section._sectPr
    pg = OxmlElement("w:pgNumType")
    pg.set(qn("w:fmt"), fmt)
    if start is not None:
        pg.set(qn("w:start"), str(start))
    sectPr.append(pg)


def shade(cell, hexcolor):
    tcPr = cell._tc.get_or_add_tcPr()
    s = OxmlElement("w:shd")
    s.set(qn("w:val"), "clear"); s.set(qn("w:color"), "auto"); s.set(qn("w:fill"), hexcolor)
    tcPr.append(s)


def institution_header():
    para("RV COLLEGE OF ENGINEERING®, BENGALURU-59", 18, True, align=WD_ALIGN_PARAGRAPH.CENTER, color=ORANGE,
         space_after=0, line=1.0)
    para("(Autonomous Institution Affiliated to VTU, Belagavi)", 11, True, align=WD_ALIGN_PARAGRAPH.CENTER,
         color=ORANGE, space_after=14, line=1.0)
    para("DEPARTMENT OF COMPUTER SCIENCE AND ENGINEERING", 13, True, align=WD_ALIGN_PARAGRAPH.CENTER,
         color=ORANGE, space_after=14, line=1.0)
    p = para(align=WD_ALIGN_PARAGRAPH.CENTER, space_after=12, line=1.0)
    p.add_run().add_picture(LOGO, width=Inches(1.15))


# ---------------- styles ----------------
st = doc.styles["Normal"]
st.font.name = FONT
st.font.size = Pt(12)
st.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
for name, size, align in (("Heading 1", 18, WD_ALIGN_PARAGRAPH.CENTER), ("Heading 2", 14, None), ("Heading 3", 12, None)):
    s = doc.styles[name]
    s.font.name = FONT; s.font.size = Pt(size); s.font.bold = True; s.font.italic = False
    s.font.color.rgb = RGBColor(0, 0, 0)
    s.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    s.element.rPr.rFonts.set(qn("w:ascii"), FONT); s.element.rPr.rFonts.set(qn("w:hAnsi"), FONT)
    if align is not None:
        s.paragraph_format.alignment = align
for cap in ("FigCaption", "TabCaption"):
    s = doc.styles.add_style(cap, 1)
    s.base_style = doc.styles["Normal"]
    s.font.name = FONT; s.font.size = Pt(11); s.font.bold = True
    s.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    s.paragraph_format.space_after = Pt(10)

sec = doc.sections[0]
sec.page_width, sec.page_height = Inches(8.5), Inches(11)
for s_ in ("left_margin", "right_margin"):
    setattr(sec, s_, Inches(1.0))
sec.top_margin, sec.bottom_margin = Inches(0.9), Inches(0.9)
page_border(sec)

# ---------------- cover ----------------
institution_header()
para(C.TITLE.upper(), 16, False, align=WD_ALIGN_PARAGRAPH.CENTER, color=BLUE, space_after=14, line=1.15)
para(C.COURSE, 12, True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=12, line=1.0)
para("VII SEMESTER", 11, True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2, line=1.0)
para("PROJECT REPORT", 11, True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=6, line=1.0)
para("Submitted by", 14, True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=6, line=1.0)
t = doc.add_table(rows=len(C.STUDENTS), cols=2)
t.alignment = WD_TABLE_ALIGNMENT.CENTER
for i, (n, u) in enumerate(C.STUDENTS):
    for j, txt in enumerate((n, u)):
        c = t.cell(i, j); c.width = Inches(2.6 if j == 0 else 1.4)
        pp = c.paragraphs[0]; pp.paragraph_format.space_after = Pt(2)
        r = pp.add_run(txt); set_font(r, 11, True)
para("Under the guidance of", 14, True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=10, space_after=6, line=1.0)
t = doc.add_table(rows=3, cols=2)
t.alignment = WD_TABLE_ALIGNMENT.CENTER
for j, (n, d) in enumerate(C.FACULTY):
    for i, (txt, col) in enumerate(((n, ORANGE), (d, None), ("Dept. of CSE, RVCE", None))):
        c = t.cell(i, j); pp = c.paragraphs[0]; pp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pp.paragraph_format.space_after = Pt(0)
        r = pp.add_run(txt); set_font(r, 12, False, color=col)
para("Bachelor of Engineering", 12, True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=12, space_after=0, line=1.15)
para("in", 12, True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=0, line=1.15)
p = para("Computer Science and Engineering ", 12, True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=0, line=1.15)
r = p.add_run(C.YEAR); set_font(r, 12, True, color=RGBColor(0x1F, 0x6F, 0xB4))
page_break()

# ---------------- certificate ----------------
institution_header()
para("CERTIFICATE", 16, True, align=WD_ALIGN_PARAGRAPH.CENTER, color=BLUE, space_after=14, line=1.0)
names = ", ".join(f"**{n} ({u})**" for n, u in C.STUDENTS[:-1]) + f" and **{C.STUDENTS[-1][0]} ({C.STUDENTS[-1][1]})**"
p = para(align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=24)
r = p.add_run("Certified that the "); set_font(r, 12)
r = p.add_run("PAGP EL"); set_font(r, 12, color=RGBColor(0xE0, 0x30, 0x30))
r = p.add_run(" titled "); set_font(r, 12)
r = p.add_run(f"‘{C.TITLE}’"); set_font(r, 12, True, True)
add_rich(p, f" is carried out by {names}, who are bonafide students of RV College of Engineering, Bengaluru, in fulfilment for the 7th semester Experiential Learning component, during the academic year {C.YEAR}. It is certified that all corrections/suggestions indicated for the Internal Assessment have been incorporated in the report deposited in the departmental library.")
t = doc.add_table(rows=1, cols=2)
for j, lines in enumerate((["Faculty Incharge,", "Department of CSE, R.V.C.E.,", "Bengaluru –59"],
                           ["Head of Department,", "Department of CSE, R.V.C.E.,", "Bengaluru –59"])):
    c = t.cell(0, j)
    for k, ln in enumerate(lines):
        pp = c.paragraphs[0] if k == 0 else c.add_paragraph()
        pp.paragraph_format.space_after = Pt(0)
        rr = pp.add_run(ln); set_font(rr, 12)
para("", space_after=30)
t = doc.add_table(rows=2, cols=2)
for j, (a, b) in enumerate((("Signature of Faculty In-charge", ""), ("Signature of Head of the Department", C.HOD))):
    for i, txt in enumerate((a, b)):
        pp = t.cell(i, j).paragraphs[0]; pp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        rr = pp.add_run(txt); set_font(rr, 12, True)
page_break()

# ---------------- declaration ----------------
institution_header()
para("DECLARATION", 16, True, align=WD_ALIGN_PARAGRAPH.CENTER, color=BLUE, space_after=14, line=1.0)
names = ", ".join(f"{n} ({u})" for n, u in C.STUDENTS[:-1]) + f" and {C.STUDENTS[-1][0]} ({C.STUDENTS[-1][1]})"
p = para(align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=14)
add_rich(p, f"We, {names}, the students of Seventh Semester B.E., Department of Computer Science and Engineering, RV College of Engineering, Bengaluru, hereby declare that the project titled “**{C.TITLE}**” has been carried out by us and submitted in fulfilment for the Internal Assessment of the Course: **{C.COURSE}** during the academic year {C.YEAR}. We also declare that the matter embodied in this report has not been submitted to any other university or institution for the award of any other degree or diploma.")
para("Place: Bengaluru", space_after=0)
para(f"Date: {C.DATE}", space_after=18)
p = para(space_after=6)
r = p.add_run("Name"); set_font(r, 12, True)
p.paragraph_format.tab_stops.add_tab_stop(Inches(5.2))
r = p.add_run("\tSignature"); set_font(r, 12, True)
for i, (n, u) in enumerate(C.STUDENTS, 1):
    para(f"{i}. {n} ({u})", space_after=10)

# ---------------- front matter (roman numbers) ----------------
sec2 = doc.add_section(WD_SECTION.NEW_PAGE)
page_numbering(sec2, "lowerRoman", 1)
sec2.footer.is_linked_to_previous = False
fp = sec2.footer.paragraphs[0]; fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
field(fp, "PAGE", "i")
# remove page border inherited by new section
for pb in sec2._sectPr.findall(qn("w:pgBorders")):
    sec2._sectPr.remove(pb)

para("ACKNOWLEDGEMENT", 16, True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=18)
for t_ in C.ACK:
    para(t_, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=10)
page_break()
para("ABSTRACT", 16, True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=18)
for t_ in C.ABSTRACT:
    para(t_, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=10)
page_break()
para("TABLE OF CONTENTS", 16, True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=12)
toc_field('TOC \\o "1-2" \\h \\z \\u', [(lvl, t, n) for lvl, t, n in LISTS["toc"]])
page_break()
para("LIST OF FIGURES", 16, True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=12)
toc_field('TOC \\h \\z \\t "FigCaption,1"', [(1, f"{n}  {c}", pg) for n, c, pg in LISTS["figs"]], plain=True)
page_break()
para("LIST OF TABLES", 16, True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=12)
toc_field('TOC \\h \\z \\t "TabCaption,1"', [(1, f"{n}  {c}", pg) for n, c, pg in LISTS["tabs"]], plain=True)

# ---------------- body (arabic numbers, running header) ----------------
sec3 = doc.add_section(WD_SECTION.NEW_PAGE)
page_numbering(sec3, "decimal", 1)
sec3.header.is_linked_to_previous = False
sec3.footer.is_linked_to_previous = False
hp = sec3.header.paragraphs[0]
r = hp.add_run(C.SHORT_TITLE); set_font(r, 12, True, True, RGBColor(0x40, 0x40, 0x40))
border_bottom(hp)
fp = sec3.footer.paragraphs[0]
fp.paragraph_format.tab_stops.add_tab_stop(Inches(6.5), alignment=2)
r = fp.add_run(f"Dept. of CSE, RVCE {C.YEAR}"); set_font(r, 10)
r = fp.add_run("\t"); set_font(r, 10)
field(fp, "PAGE", "1")
border_top(fp)


def divider(n, title):
    for _ in range(9):
        para("", space_after=6)
    para(f"CHAPTER-{n}", 20, True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=6, line=1.0)
    para(title.upper(), 18, True, align=WD_ALIGN_PARAGRAPH.CENTER, line=1.15)


def table_block(num, caption, header, rows, widths):
    p = para(f"{num} {caption}", style="TabCaption", line=1.0, space_after=4, space_before=6)
    p.paragraph_format.keep_with_next = True
    t = doc.add_table(rows=1 + len(rows), cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    trPr = t.rows[0]._tr.get_or_add_trPr()
    th = OxmlElement("w:tblHeader"); th.set(qn("w:val"), "true"); trPr.append(th)
    for j, h in enumerate(header):
        c = t.cell(0, j); shade(c, "D9E2F3")
        pp = c.paragraphs[0]; pp.paragraph_format.space_after = Pt(0)
        rr = pp.add_run(h); set_font(rr, 10.5, True)
    for i, row in enumerate(rows, 1):
        for j, v in enumerate(row):
            pp = t.cell(i, j).paragraphs[0]; pp.paragraph_format.space_after = Pt(0)
            add_rich(pp, v, 10.5)
    if widths:
        for row in t.rows:
            for j, w in enumerate(widths):
                row.cells[j].width = Inches(w)
    para("", space_after=4, line=1.0)


first = True
for b in C.B:
    k = b[0]
    if k == "chapter":
        if not first:
            page_break()
        first = False
        divider(b[1], b[2])
        page_break()
        h = doc.add_paragraph(style="Heading 1")
        r = h.add_run(f"CHAPTER {b[1]}"); set_font(r, 16, True)
        r.add_break()
        r = h.add_run(b[2]); set_font(r, 18, True)
        h.paragraph_format.space_after = Pt(12)
    elif k == "h2":
        h = doc.add_paragraph(style="Heading 2")
        r = h.add_run(f"{b[1]}  {b[2]}"); set_font(r, 14, True)
        h.paragraph_format.space_before = Pt(12); h.paragraph_format.space_after = Pt(6)
    elif k == "h3":
        h = doc.add_paragraph(style="Heading 3")
        r = h.add_run(b[1]); set_font(r, 12, True)
        h.paragraph_format.space_before = Pt(8); h.paragraph_format.space_after = Pt(4)
    elif k == "p":
        para(b[1], align=WD_ALIGN_PARAGRAPH.JUSTIFY)
    elif k in ("ul", "ol"):
        for i, it in enumerate(b[1], 1):
            p = doc.add_paragraph(style="List Bullet" if k == "ul" else "List Number")
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.line_spacing = 1.5; p.paragraph_format.space_after = Pt(4)
            add_rich(p, it)
    elif k == "eq":
        para(b[1], 12, False, True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=4, space_after=8)
    elif k == "table":
        table_block(b[1], b[2], b[3], b[4], b[5])
    elif k == "fig":
        p = para(align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2, space_before=6, line=1.0)
        p.paragraph_format.keep_with_next = True
        p.add_run().add_picture(os.path.join(FIG, b[1]), width=Inches(b[4]))
        para(f"{b[2]} {b[3]}", style="FigCaption", line=1.0)

# references
page_break()
h = doc.add_paragraph(style="Heading 1")
r = h.add_run("REFERENCES"); set_font(r, 16, True)
for i, ref in enumerate(C.REFERENCES, 1):
    p = para(f"[{i}] {ref}", align=WD_ALIGN_PARAGRAPH.JUSTIFY, line=1.15, space_after=6)
    p.paragraph_format.left_indent = Inches(0.4); p.paragraph_format.first_line_indent = Inches(-0.4)

page_break()
h = doc.add_paragraph(style="Heading 1")
r = h.add_run("APPENDIX 1: CODE AND DATA"); set_font(r, 16, True)
for b in C.APPENDIX:
    if b[0] == "h3":
        h = doc.add_paragraph(style="Heading 3"); r = h.add_run(b[1]); set_font(r, 12, True)
    elif b[0] == "p":
        para(b[1], align=WD_ALIGN_PARAGRAPH.JUSTIFY)
    elif b[0] == "table":
        table_block(b[1], b[2], b[3], b[4], b[5])

# ask Word to refresh the TOC fields when the file is opened
upd = OxmlElement("w:updateFields"); upd.set(qn("w:val"), "true")
doc.settings.element.append(upd)
doc.save(OUT)
print("wrote", OUT)
