# Builds the PDF version of the report: HTML -> headless Edge -> PyMuPDF (headers, footers, page numbers, TOC numbers).
import html
import os
import re
import subprocess

import pymupdf

import content as C

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "PAGP_EL_Report_kvpi.pdf")
TMP_HTML = os.path.join(HERE, "_report.html")
TMP_PDF = os.path.join(HERE, "_raw.pdf")
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


def rich(t):
    t = html.escape(t, quote=False)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"\*([^*]+)\*", r"<i>\1</i>", t)
    return t


CSS = """
@page { size: 8.5in 11in; margin: 1.0in 1.0in 0.95in 1.0in; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { font-family: 'Times New Roman', Times, serif; font-size: 12pt; line-height: 1.5; color: #000; margin: 0; }
.page { break-before: page; }
.center { text-align: center; }
p { text-align: justify; margin: 0 0 8pt 0; }
.inst { color: #E36C0A; font-weight: bold; text-align: center; margin: 0; line-height: 1.25; }
.inst1 { font-size: 18pt; } .inst2 { font-size: 11pt; margin-bottom: 14pt; } .inst3 { font-size: 13pt; margin-bottom: 12pt; }
.logo { display: block; margin: 0 auto 14pt auto; width: 1.15in; }
.covertitle { color: #2F5496; font-size: 16pt; text-align: center; margin: 4pt 0 14pt; line-height: 1.25; }
.bold { font-weight: bold; }
.cov td { padding: 1pt 14pt; font-weight: bold; font-size: 11pt; }
.fac td { padding: 0 40pt; text-align: center; font-size: 12pt; line-height: 1.3; }
.orange { color: #E36C0A; } .blueyr { color: #1F6FB4; }
.cert-h { color: #2F5496; font-size: 16pt; font-weight: bold; text-align: center; margin: 6pt 0 16pt; }
.front-h { font-size: 16pt; font-weight: bold; text-align: center; margin: 0 0 18pt; }
.toc a { color: #000; text-decoration: none; }
.toc .row { display: flex; align-items: baseline; line-height: 1.55; }
.toc .row .t { flex: 0 1 auto; padding-right: 4pt; }
.toc .row .d { flex: 1 1 auto; border-bottom: 1px dotted #555; margin: 0 4pt; transform: translateY(-3pt); }
.toc .row .n { flex: 0 0 auto; min-width: 22pt; text-align: right; }
.toc .l1 { font-weight: bold; margin-top: 6pt; }
.toc .l2 { padding-left: 24pt; }
.divider { height: 8.6in; display: flex; flex-direction: column; justify-content: center; align-items: center; text-align: center; }
.divider .c { font-size: 22pt; font-weight: bold; margin-bottom: 10pt; }
.divider .t { font-size: 19pt; font-weight: bold; line-height: 1.3; max-width: 5.6in; }
h1 { margin: 0 0 14pt; font-weight: bold; }
h1 .c { display: block; font-size: 16pt; text-align: left; }
h1 .t { display: block; font-size: 18pt; text-align: center; }
h1.plain { font-size: 16pt; text-align: center; }
h2 { font-size: 14pt; margin: 14pt 0 6pt; break-after: avoid; }
h3 { font-size: 12pt; margin: 10pt 0 4pt; break-after: avoid; }
ul, ol { margin: 0 0 8pt 0; padding-left: 26pt; }
li { text-align: justify; margin-bottom: 3pt; }
.eq { text-align: center; font-style: italic; margin: 4pt 0 10pt; }
figure { margin: 8pt 0 10pt; text-align: center; break-inside: avoid; }
figure img { max-width: 100%; }
figcaption, .tcap { font-weight: bold; font-size: 11pt; text-align: center; line-height: 1.3; }
figcaption { margin-top: 4pt; }
.tcap { margin: 8pt 0 4pt; break-after: avoid; }
table.data { border-collapse: collapse; margin: 0 auto 12pt; font-size: 10.5pt; line-height: 1.3; width: 100%; }
table.data th { background: #D9E2F3; border: 1px solid #000; padding: 3pt 5pt; text-align: left; }
table.data td { border: 1px solid #000; padding: 3pt 5pt; vertical-align: top; }
table.data tr { break-inside: avoid; }
.ref { padding-left: 0.4in; text-indent: -0.4in; line-height: 1.3; text-align: left; margin-bottom: 6pt; }
.sig td { font-weight: bold; text-align: center; padding: 0 20pt; }
"""


LISTS = {}


def build_html(nums):
    """nums: dict anchor-id -> page label (string)."""
    h = [f"<!doctype html><html><head><meta charset='utf-8'><title>{html.escape(C.TITLE)}</title><style>{CSS}</style></head><body>"]
    logo = "file:///" + os.path.join(HERE, "logo.png").replace("\\", "/")

    def inst():
        h.append("<div class='inst inst1'>RV COLLEGE OF ENGINEERING<sup>&reg;</sup>, BENGALURU-59</div>")
        h.append("<div class='inst inst2'>(Autonomous Institution Affiliated to VTU, Belagavi)</div>")
        h.append("<div class='inst inst3'>DEPARTMENT OF COMPUTER SCIENCE AND ENGINEERING</div>")
        h.append(f"<img class='logo' src='{logo}'>")

    # cover
    h.append("<div>")
    inst()
    h.append(f"<div class='covertitle'>{html.escape(C.TITLE.upper())}</div>")
    h.append(f"<div class='center bold' style='margin-bottom:12pt'>{C.COURSE}</div>")
    h.append("<div class='center bold' style='font-size:11pt;line-height:1.4'>VII SEMESTER<br>PROJECT REPORT</div>")
    h.append("<div class='center bold' style='font-size:14pt;margin:8pt 0 6pt'>Submitted by</div>")
    h.append("<table class='cov' style='margin:0 auto'>" + "".join(f"<tr><td>{n}</td><td>{u}</td></tr>" for n, u in C.STUDENTS) + "</table>")
    h.append("<div class='center bold' style='font-size:14pt;margin:14pt 0 6pt'>Under the guidance of</div>")
    h.append("<table class='fac' style='margin:0 auto'><tr>" + "".join(f"<td><span class='orange'>{n}</span><br>{d}<br>Dept. of CSE, RVCE</td>" for n, d in C.FACULTY) + "</tr></table>")
    h.append(f"<div class='center bold' style='margin-top:16pt;line-height:1.35'>Bachelor of Engineering<br>in<br>Computer Science and Engineering <span class='blueyr'>{C.YEAR}</span></div>")
    h.append("</div>")

    # certificate
    names = ", ".join(f"<b>{n} ({u})</b>" for n, u in C.STUDENTS[:-1]) + f" and <b>{C.STUDENTS[-1][0]} ({C.STUDENTS[-1][1]})</b>"
    h.append("<div class='page'>")
    inst()
    h.append("<div class='cert-h'>CERTIFICATE</div>")
    h.append(f"<p>Certified that the <span style='color:#E03030'>PAGP EL</span> titled <b><i>&lsquo;{html.escape(C.TITLE)}&rsquo;</i></b> is carried out by {names}, who are bonafide students of RV College of Engineering, Bengaluru, in fulfilment for the 7th semester Experiential Learning component, during the academic year {C.YEAR}. It is certified that all corrections/suggestions indicated for the Internal Assessment have been incorporated in the report deposited in the departmental library.</p>")
    h.append("<table style='width:100%;margin-top:34pt;line-height:1.3'><tr><td>Faculty Incharge,<br>Department of CSE, R.V.C.E.,<br>Bengaluru &ndash;59</td><td style='text-align:right'><div style='display:inline-block;text-align:left'>Head of Department,<br>Department of CSE, R.V.C.E.,<br>Bengaluru &ndash;59</div></td></tr></table>")
    h.append(f"<table class='sig' style='width:100%;margin-top:50pt'><tr><td>Signature of Faculty In-charge</td><td>Signature of Head of the Department<br>{C.HOD}</td></tr></table>")
    h.append("</div>")

    # declaration
    names = ", ".join(f"{n} ({u})" for n, u in C.STUDENTS[:-1]) + f" and {C.STUDENTS[-1][0]} ({C.STUDENTS[-1][1]})"
    h.append("<div class='page'>")
    inst()
    h.append("<div class='cert-h'>DECLARATION</div>")
    h.append(f"<p>We, {names}, the students of Seventh Semester B.E., Department of Computer Science and Engineering, RV College of Engineering, Bengaluru, hereby declare that the project titled &ldquo;<b>{html.escape(C.TITLE)}</b>&rdquo; has been carried out by us and submitted in fulfilment for the Internal Assessment of the Course: <b>{C.COURSE}</b> during the academic year {C.YEAR}. We also declare that the matter embodied in this report has not been submitted to any other university or institution for the award of any other degree or diploma.</p>")
    h.append(f"<p style='margin-top:14pt'>Place: Bengaluru<br>Date: {C.DATE}</p>")
    h.append("<table style='width:100%;margin-top:14pt;line-height:2.2'><tr><td class='bold'>Name</td><td class='bold' style='text-align:right'>Signature</td></tr>"
             + "".join(f"<tr><td>{i}. {n} ({u})</td><td></td></tr>" for i, (n, u) in enumerate(C.STUDENTS, 1)) + "</table>")
    h.append("</div>")

    # acknowledgement / abstract
    h.append("<div class='page' id='front'><div class='front-h'>ACKNOWLEDGEMENT</div>" + "".join(f"<p>{rich(t)}</p>" for t in C.ACK) + "</div>")
    h.append("<div class='page' id='abstract'><div class='front-h'>ABSTRACT</div>" + "".join(f"<p>{rich(t)}</p>" for t in C.ABSTRACT) + "</div>")

    # TOC
    toc, figs, tabs = [], [], []
    sec_i = 0
    for b in C.B:
        if b[0] == "chapter":
            toc.append((1, f"Chapter {b[1]}: {b[2]}", f"div{b[1]}"))
        elif b[0] == "h2":
            sec_i += 1
            toc.append((2, f"{b[1]}  {b[2]}", f"s{sec_i}"))
        elif b[0] == "fig":
            figs.append((b[2], b[3], "f_" + b[2].split()[-1].replace(".", "_")))
        elif b[0] == "table":
            tabs.append((b[1], b[2], "t_" + b[1].split()[-1].replace(".", "_")))
    toc.append((1, "References", "refs"))
    toc.append((1, "Appendix 1: Code and Data", "appx"))
    for b in C.APPENDIX:
        if b[0] == "table":
            tabs.append((b[1], b[2], "t_" + b[1].split()[-1].replace(".", "_")))
    LISTS.update(toc=toc, figs=figs, tabs=tabs)

    def row(cls, text, aid):
        return f"<div class='row {cls}'><a class='t' href='#{aid}'>{text}</a><span class='d'></span><span class='n'>{nums.get(aid, '00')}</span></div>"

    h.append("<div class='page toc'><div class='front-h'>TABLE OF CONTENTS</div>")
    h.append(row("l1", "Abstract", "abstract"))
    h.append(row("l1", "List of Figures", "lof"))
    h.append(row("l1", "List of Tables", "lot"))
    for lvl, text, aid in toc:
        h.append(row(f"l{lvl}", html.escape(text), aid))
    h.append("</div>")
    h.append("<div class='page toc' id='lof'><div class='front-h'>LIST OF FIGURES</div>")
    for num, cap, aid in figs:
        h.append(row("l2' style='padding-left:0", f"{num}&nbsp;&nbsp;{html.escape(cap)}", aid))
    h.append("</div>")
    h.append("<div class='page toc' id='lot'><div class='front-h'>LIST OF TABLES</div>")
    for num, cap, aid in tabs:
        h.append(row("l2' style='padding-left:0", f"{num}&nbsp;&nbsp;{html.escape(cap)}", aid))
    h.append("</div>")

    # body
    sec_i = 0

    def table_html(b):
        aid = "t_" + b[1].split()[-1].replace(".", "_")
        cols = ""
        if b[5]:
            tot = sum(b[5])
            cols = "<colgroup>" + "".join(f"<col style='width:{w / tot * 100:.1f}%'>" for w in b[5]) + "</colgroup>"
        out = [f"<div class='tcap' id='{aid}'>{b[1]} {html.escape(b[2])}</div><table class='data'>{cols}<thead><tr>"]
        out += [f"<th>{rich(x)}</th>" for x in b[3]]
        out.append("</tr></thead><tbody>")
        for r in b[4]:
            out.append("<tr>" + "".join(f"<td>{rich(x)}</td>" for x in r) + "</tr>")
        out.append("</tbody></table>")
        return "".join(out)

    first = True
    for b in C.B:
        k = b[0]
        if k == "chapter":
            h.append(f"<div class='page divider' id='div{b[1]}'><div class='c'>CHAPTER-{b[1]}</div><div class='t'>{html.escape(b[2].upper())}</div></div>")
            first = False
            h.append(f"<h1 class='page' id='ch{b[1]}'><span class='c'>CHAPTER {b[1]}</span><span class='t'>{html.escape(b[2])}</span></h1>")
        elif k == "h2":
            sec_i += 1
            h.append(f"<h2 id='s{sec_i}'>{b[1]}&nbsp;&nbsp;{html.escape(b[2])}</h2>")
        elif k == "h3":
            h.append(f"<h3>{html.escape(b[1])}</h3>")
        elif k == "p":
            h.append(f"<p>{rich(b[1])}</p>")
        elif k in ("ul", "ol"):
            h.append(f"<{k}>" + "".join(f"<li>{rich(x)}</li>" for x in b[1]) + f"</{k}>")
        elif k == "eq":
            h.append(f"<div class='eq'>{html.escape(b[1])}</div>")
        elif k == "table":
            h.append(table_html(b))
        elif k == "fig":
            aid = "f_" + b[2].split()[-1].replace(".", "_")
            src = "file:///" + os.path.join(HERE, "fig", b[1]).replace("\\", "/")
            h.append(f"<figure id='{aid}'><img src='{src}' style='width:{b[4]}in'><figcaption>{b[2]} {html.escape(b[3])}</figcaption></figure>")
    h.append("<h1 class='page plain' id='refs'>REFERENCES</h1>")
    for i, r in enumerate(C.REFERENCES, 1):
        h.append(f"<p class='ref'>[{i}]&nbsp;&nbsp;{html.escape(r)}</p>")
    h.append("<h1 class='page plain' id='appx'>APPENDIX 1: CODE AND DATA</h1>")
    for b in C.APPENDIX:
        if b[0] == "h3":
            h.append(f"<h3>{html.escape(b[1])}</h3>")
        elif b[0] == "p":
            h.append(f"<p>{rich(b[1])}</p>")
        elif b[0] == "table":
            h.append(table_html(b))
    h.append("</body></html>")
    return "\n".join(h)


def render(nums):
    with open(TMP_HTML, "w", encoding="utf-8") as f:
        f.write(build_html(nums))
    if os.path.exists(TMP_PDF):
        os.remove(TMP_PDF)
    subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--allow-file-access-from-files",
                    f"--print-to-pdf={TMP_PDF}", "file:///" + TMP_HTML.replace("\\", "/")],
                   check=True, capture_output=True, timeout=180)
    return pymupdf.open(TMP_PDF)


def roman(n):
    vals = [(10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")]
    s = ""
    for v, r in vals:
        while n >= v:
            s += r; n -= v
    return s


def anchor_pages(doc):
    """Map anchor id -> 0-based page, using the internal links of the TOC pages."""
    res = {}
    for pno in range(len(doc)):
        for ln in doc[pno].get_links():
            if ln.get("kind") == pymupdf.LINK_GOTO or ln.get("kind") == pymupdf.LINK_NAMED:
                txt = doc[pno].get_textbox(ln["from"]).strip()
                tgt = ln.get("page", -1)
                if tgt is None or tgt < 0:
                    continue
                res[(pno, round(ln["from"].y0))] = (txt, tgt)
    return res


def page_of(doc, text):
    for pno in range(len(doc)):
        if text in doc[pno].get_text():
            return pno
    return None


def compute(doc):
    front = page_of(doc, "ACKNOWLEDGEMENT")
    body = page_of(doc, "CHAPTER-1")
    links = anchor_pages(doc)
    return front, body, links


# pass 1: find where things land
doc = render({})
front, body, links = compute(doc)
# build anchor -> page by matching link order to the TOC rows we generated
html_src = build_html({})
ids = re.findall(r"<a class='t' href='#([^']+)'>", html_src)
ordered = [v for _, v in sorted(links.items(), key=lambda kv: (kv[0][0], kv[0][1]))]
assert len(ordered) == len(ids), (len(ordered), len(ids))
nums = {}
for aid, (_, tgt) in zip(ids, ordered):
    nums[aid] = roman(tgt - front + 1) if tgt < body else str(tgt - body + 1)
doc.close()
# page numbers for the DOCX builder, which writes the same lists as pre-filled Word fields
import json
json.dump({"toc": [[lvl, t, nums.get(a, "")] for lvl, t, a in LISTS["toc"]],
           "figs": [[n, c, nums.get(a, "")] for n, c, a in LISTS["figs"]],
           "tabs": [[n, c, nums.get(a, "")] for n, c, a in LISTS["tabs"]]},
          open(os.path.join(HERE, "toc.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# pass 2: real numbers, then stamp headers and footers
doc = render(nums)
front2, body2, links2 = compute(doc)
assert (front2, body2) == (front, body), "pagination changed between passes"
W, H = doc[0].rect.width, doc[0].rect.height
for pno in range(len(doc)):
    pg = doc[pno]
    if pno < front:
        # template: double border on cover, certificate and declaration
        pg.draw_rect(pymupdf.Rect(24, 24, W - 24, H - 24), color=(0, 0, 0), width=1.2)
        pg.draw_rect(pymupdf.Rect(28, 28, W - 28, H - 28), color=(0, 0, 0), width=0.5)
        continue
    if pno < body:
        lab = roman(pno - front + 1)
        pg.insert_text(pymupdf.Point(W / 2 - pymupdf.get_text_length(lab, "tiro", 11) / 2, H - 36), lab,
                       fontname="tiro", fontsize=11)
        continue
    # running header
    pg.insert_text(pymupdf.Point(72, 50), C.SHORT_TITLE, fontname="tibi", fontsize=11.5, color=(0.25, 0.25, 0.25))
    pg.draw_line(pymupdf.Point(72, 56), pymupdf.Point(W - 72, 56), color=(0.18, 0.33, 0.59), width=1.4)
    # footer
    pg.draw_line(pymupdf.Point(72, H - 52), pymupdf.Point(W - 72, H - 52), color=(0.18, 0.33, 0.59), width=1.0)
    pg.insert_text(pymupdf.Point(72, H - 38), f"Dept. of CSE, RVCE {C.YEAR}", fontname="tiro", fontsize=10)
    lab = str(pno - body + 1)
    pg.insert_text(pymupdf.Point(W - 72 - pymupdf.get_text_length(lab, "tiro", 10), H - 38), lab, fontname="tiro", fontsize=10)
doc.set_metadata({"title": C.TITLE, "author": ", ".join(n for n, _ in C.STUDENTS), "subject": C.COURSE_SHORT})
doc.save(OUT, garbage=3, deflate=True)
print("wrote", OUT, "pages:", len(doc), "front at", front + 1, "body at", body + 1)
doc.close()
os.remove(TMP_PDF)
