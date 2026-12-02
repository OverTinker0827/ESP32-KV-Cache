# QA preview for decks built without LibreOffice/PowerPoint on this machine: draws every shape, wraps every text box
# with real font metrics (Arial scaled to Inter's width), lays out tables row by row, and flags overflow.
# usage: python preview.py deck.pptx outdir   -> outdir/slide-NN.png and a printed list of problems
import os
import sys
import zipfile

from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.util import Emu

DPI = 60
WIDEN = 1.07            # Inter is about 7 % wider than Arial at the same size
FONT_R = "C:/Windows/Fonts/arial.ttf"
FONT_B = "C:/Windows/Fonts/arialbd.ttf"
_cache = {}


def font(pt, bold):
    k = (round(pt * 2) / 2, bold)
    if k not in _cache:
        _cache[k] = ImageFont.truetype(FONT_B if bold else FONT_R, max(1, int(pt * DPI / 72 * WIDEN)))
    return _cache[k]


def px(emu):
    return Emu(emu).inches * DPI


def wrap(runs_by_para, width_px):
    """runs_by_para: list of paragraphs, each a list of (text, pt, bold). Returns list of (line_text, pt, bold), height."""
    lines, h = [], 0.0
    for para in runs_by_para:
        if not para:
            continue
        pt = max(r[1] for r in para)
        bold = any(r[2] for r in para)
        f = font(pt, bold)
        text = "".join(r[0] for r in para)
        cur = ""
        for word in text.split(" "):
            cand = (cur + " " + word) if cur else word
            if f.getlength(cand) <= width_px or not cur:
                cur = cand
            else:
                lines.append((cur, pt, bold)); cur = word
        lines.append((cur, pt, bold))
        h += 0  # computed below
    total = sum(l[1] * 1.2 * DPI / 72 for l in lines)
    return lines, total


def para_runs(tf, default_pt=18):
    out = []
    for p in tf.paragraphs:
        runs = []
        for r in p.runs:
            pt = r.font.size.pt if r.font.size else default_pt
            runs.append((r.text, pt, bool(r.font.bold)))
        if not runs and p.text:
            runs.append((p.text, default_pt, False))
        out.append(runs)
    return out


def hexcol(fill):
    try:
        if fill.type == 1:
            return "#" + str(fill.fore_color.rgb)
    except Exception:
        pass
    return None


def render(path, outdir):
    os.makedirs(outdir, exist_ok=True)
    prs = Presentation(path)
    W, H = px(prs.slide_width), px(prs.slide_height)
    problems = []
    for n, slide in enumerate(prs.slides, 1):
        img = Image.new("RGB", (int(W), int(H)), "#FAF7F0")
        d = ImageDraw.Draw(img)
        shapes = list(slide.slide_layout.shapes) + list(slide.shapes)
        for sh in shapes:
            if sh.is_placeholder and sh in slide.slide_layout.shapes and not sh.has_text_frame:
                continue
            x, y, w, h = px(sh.left or 0), px(sh.top or 0), px(sh.width or 0), px(sh.height or 0)
            name = f"slide {n} '{(sh.text_frame.text[:40] if sh.has_text_frame else sh.shape_type)}'"
            if sh.shape_type == MSO_SHAPE_TYPE.PICTURE:
                d.rectangle([x, y, x + w, y + h], outline="#999", fill="#ddd")
                continue
            if sh.has_chart:
                d.rectangle([x, y, x + w, y + h], outline="#9D0517", fill="#fff")
                ch = sh.chart
                t = ch.chart_title.text_frame.text if ch.has_title else "chart"
                d.text((x + 6, y + 4), "[chart] " + t, fill="#333", font=font(14, True))
                try:
                    cats = list(ch.plots[0].categories)
                    d.text((x + 6, y + 24), ", ".join(map(str, cats))[:90], fill="#666", font=font(11, False))
                except Exception:
                    pass
                if x + w > W + 1 or y + h > H + 1:
                    problems.append(f"{name}: chart off the slide")
                continue
            if sh.has_table:
                tbl = sh.table
                cols = [px(c.width) for c in tbl.columns]
                cy = y
                for r in tbl.rows:
                    rh = px(r.height)
                    need = 0
                    for j, cell in enumerate(r.cells):
                        runs = para_runs(cell.text_frame, 15)
                        _, th = wrap(runs, cols[j] - 0.24 * DPI)
                        need = max(need, th + 0.12 * DPI)
                    rh = max(rh, need)
                    cx = x
                    for j, cell in enumerate(r.cells):
                        fc = hexcol(cell.fill) or "#fff"
                        d.rectangle([cx, cy, cx + cols[j], cy + rh], outline="#E2DBCD", fill=fc)
                        lines, th = wrap(para_runs(cell.text_frame, 15), cols[j] - 0.24 * DPI)
                        ty = cy + (rh - th) / 2
                        for lt, pt, b in lines:
                            col = "#fff" if fc.upper() in ("#20342E",) else "#161616"
                            d.text((cx + 0.12 * DPI, ty), lt, fill=col, font=font(pt, b))
                            ty += pt * 1.2 * DPI / 72
                        cx += cols[j]
                    cy += rh
                if cy > 10.35 * DPI:
                    problems.append(f"slide {n} table: bottom at {cy / DPI:.2f} in (footer at 10.45)")
                continue
            fc = None
            try:
                fc = hexcol(sh.fill)
            except Exception:
                pass
            geo = sh._element.find(".//{http://schemas.openxmlformats.org/drawingml/2006/main}prstGeom")
            st = geo.get("prst") if geo is not None else ""
            if sh.shape_type == MSO_SHAPE_TYPE.LINE or st == "line":
                d.line([x, y, x + w, y + h], fill="#A8917E", width=2)
            elif fc:
                if st == "ellipse":
                    d.ellipse([x, y, x + w, y + h], fill=fc, outline="#ccc")
                else:
                    d.rectangle([x, y, x + w, y + h], fill=fc, outline="#ccc")
            if sh.has_text_frame and sh.text_frame.text.strip():
                runs = para_runs(sh.text_frame, 18)
                lines, th = wrap(runs, max(4, w))
                widest = max(font(pt, b).getlength(lt) for lt, pt, b in lines)
                color = "#161616"
                try:
                    r0 = sh.text_frame.paragraphs[0].runs[0]
                    if r0.font.color and r0.font.color.type is not None and r0.font.color.rgb:
                        color = "#" + str(r0.font.color.rgb)
                except Exception:
                    pass
                ty = y
                if sh.text_frame.vertical_anchor is not None and "MIDDLE" in str(sh.text_frame.vertical_anchor):
                    ty = y + (h - th) / 2
                for lt, pt, b in lines:
                    d.text((x, ty), lt, fill=color, font=font(pt, b))
                    ty += pt * 1.2 * DPI / 72
                if th > h + 2 and h > 0:
                    problems.append(f"{name}: text {th / DPI:.2f} in tall in a {h / DPI:.2f} in box")
                if widest > w + 2 and len(lines) == 1 and " " not in lines[0][0]:
                    problems.append(f"{name}: single word wider than its box")
                if x + w > W + 1 or y + h > H + 1:
                    problems.append(f"{name}: box off the slide")
        img.save(os.path.join(outdir, f"slide-{n:02d}.png"))
    return problems


def strip_dirs(path):
    tmp = path + ".tmp"
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            if not item.filename.endswith("/"):
                zout.writestr(item, zin.read(item.filename))
    os.replace(tmp, path)


if __name__ == "__main__":
    strip_dirs(sys.argv[1])
    probs = render(sys.argv[1], sys.argv[2])
    print("\n".join(probs) if probs else "no overflow found")
