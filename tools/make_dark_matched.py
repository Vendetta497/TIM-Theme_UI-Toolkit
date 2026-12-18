#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""make_dark_matched.py - build the dark theme matching the classic light theme.

Pipeline (all on a fresh unpack of the pristine backups into ../src_dark):
  1. standard dark base  : makedark.py (theme.xml) + skinpatch.py (bitmaps)
                           + gmdark.py (compiled gmd colours)
  2. classic-Design layer with a night palette:
       - diagonal two-tone blue frame (nav strip + title chevron), darker tones
       - conversation list panel  : deep teal-slate gradient (replaces aqua)
       - selected tab / sidebar    : deep aqua tile
       - chat background           : night-winter gradient with snow crystals
       - bubbles                   : dark gray incoming / classic blue outgoing
       - circular avatar masks, custom list icons, send button, muted badges
  3. pack to ../out (used by switch_tim_theme.ps1 for dark mode)

Usage:
    python make_dark_matched.py            # rebuild src_dark and pack ../out
    python make_dark_matched.py --no-pack  # only prepare ../src_dark
"""
import argparse
import io
import os
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from PIL import Image, ImageDraw  # noqa: E402
import numpy as np  # noqa: E402

import make_classic as mc  # noqa: E402
import gmd_tree as tree  # noqa: E402
import rdb  # noqa: E402

DARK_SRC = os.path.join(ROOT, "src_dark")
OUT = os.path.join(ROOT, "out")

# --------------------------------------------------------------------- palette
# diagonal frame: original light -> matching dark (same hue family, ~22% darker)
ORIG_L = np.array((43.0, 150.0, 236.0))
ORIG_M = np.array((62.0, 88.0, 201.0))
ORIG_D = np.array((52.0, 72.0, 161.0))
DARK_L = np.array((32.0, 117.0, 194.0))   # #2075C2
DARK_M = np.array((44.0, 71.0, 157.0))    # #2C479D
DARK_D = np.array((32.0, 46.0, 110.0))    # #202E6E

PANEL_TOP = (32, 50, 62)                  # #20323E  conversation list top
PANEL_BOTTOM = (27, 42, 60)               # #1B2A3C  conversation list bottom
SELECTED_FILL = "#266486"                 # selected tab / sidebar tile
BADGE_RGB = (48, 104, 134)                # muted unread badge tint

BUBBLE_IN = (48, 57, 70, 255)             # #303946  incoming bubble on dark
BUBBLE_OUT = (30, 159, 255, 255)          # #1E9FFF classic blue

SNOW_BG = [(18, 34, 46), (22, 30, 56), (17, 38, 60), (21, 46, 78)]
SNOW_INK = (206, 230, 255)                # bright icy crystals on dark bg


def _set_module_src(src):
    mc.SRC = src
    mc.BUBBLE_DIR = os.path.join(src, "Res", "appframework", "misc", "bubble", "0")
    mc.GMD = os.path.join(src, "Xtml", "chatframe", "newchatframe_tim.xml_ChatFrameContent.gmd")


# ------------------------------------------------------------------ dark base
def build_dark_base():
    for name, bak in [("Default", "Default.rdb.orig"), ("Res", "Res.rdb.orig"),
                      ("Xtml", "Xtml.rdb.orig")]:
        d = os.path.join(DARK_SRC, name)
        rdb.cmd_unpack(os.path.join(ROOT, "backup", bak), d)

    def run(script, *args):
        r = subprocess.run([sys.executable, os.path.join(HERE, script), *args],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            raise RuntimeError("%s failed: %s\n%s" % (script, r.stdout, r.stderr))
        last = (r.stdout or "").strip().splitlines()
        print("  %-12s %s" % (script, last[-1] if last else "ok"))

    run("makedark.py", os.path.join(DARK_SRC, "Default", "appframework", "config", "theme.xml"))
    run("skinpatch.py", "apply", os.path.join(DARK_SRC, "Default"))
    run("skinpatch.py", "apply", os.path.join(DARK_SRC, "Res"))
    run("gmdark.py", os.path.join(DARK_SRC, "Default"))
    run("gmdark.py", os.path.join(DARK_SRC, "Xtml"))
    print("dark base ready in", DARK_SRC)


# ----------------------------------------------------- dark design assets
def _recolor_blues(rgb):
    """Map the three-colour classic diagonal palette onto the darker palette."""
    arr = rgb.astype(np.float32)

    def seg(p, a, b):
        ab = b - a
        denom = float((ab * ab).sum()) or 1.0
        t = np.clip(((p - a) * ab).sum(-1) / denom, 0, 1)
        proj = a + t[..., None] * ab
        d2 = ((p - proj) ** 2).sum(-1)
        return t, d2

    t0, d0 = seg(arr, ORIG_L, ORIG_M)
    t1, d1 = seg(arr, ORIG_M, ORIG_D)
    c0 = DARK_L + (DARK_M - DARK_L) * t0[..., None]
    c1 = DARK_M + (DARK_D - DARK_M) * t1[..., None]
    out = np.where((d0 <= d1)[..., None], c0, c1)
    return np.clip(np.rint(out), 0, 255).astype(np.uint8)


def dark_diagonal_art():
    """Recoloured 1378x853 diagonal artwork + saved preview file."""
    art = Image.open(os.path.join(HERE, "diagonal.png")).convert("RGB")
    if art.size != (1378, 853):
        raise ValueError("Expected 1378x853 background")
    arr = np.array(art)
    dark = Image.fromarray(_recolor_blues(arr), "RGB")
    # replace the unused light placeholders in the preview: page bg / list col
    prev = np.array(dark)
    white = (arr[:, :, 0] > 250) & (arr[:, :, 1] > 250) & (arr[:, :, 2] > 250)
    page = (arr[:, :, 0] == 245) & (arr[:, :, 1] == 246) & (arr[:, :, 2] == 247)
    prev[white] = (27, 42, 60)
    prev[page] = (24, 28, 34)
    Image.fromarray(prev, "RGB").save(os.path.join(HERE, "diagonal_dark.png"))
    return dark


def dark_snow_texture():
    """Night-winter chat background: dark gradient + subtle icy snow crystals."""
    import random, math
    rng = random.Random(521)
    w, h, s = 1200, 800, 4
    bg = Image.new("RGB", (2, 2))
    bg.putdata(SNOW_BG)
    bg = bg.resize((w * 2, h * 2), Image.Resampling.BILINEAR).crop((600, 400, 1800, 1200))
    mask = Image.new("L", (w * s, h * s))
    d = ImageDraw.Draw(mask)

    def dot(x, y, r, ink, fill=False):
        d.ellipse(((x - r) * s, (y - r) * s, (x + r) * s, (y + r) * s),
                  outline=ink, width=4, fill=ink if fill else None)

    cells = []
    for lo, hi, n in [(30, 51, 230), (14, 29, 550), (6, 14, 950), (1, 3, 3200)]:
        for _ in range(n):
            x, y, r = rng.uniform(-8, w + 8), rng.uniform(-8, h + 8), rng.uniform(lo, hi)
            if any((x - u) ** 2 + (y - v) ** 2 < (r + a + 3) ** 2 for u, v, a in cells):
                continue
            cells.append((x, y, r))
            ink = rng.randint(86, 140)
            if r < 4:
                dot(x, y, r, ink, r < 1.7)
                continue
            style = rng.randrange(5)
            count = 6 if r > 14 or style != 1 else 4
            angle = rng.random() * math.pi
            for k in range(count):
                t = angle + 2 * math.pi * k / count
                c, b = math.cos(t) * r, math.sin(t) * r

                def line(*points):
                    d.line([((x + c * u - b * v) * s, (y + b * u + c * v) * s) for u, v in points],
                           fill=ink, width=4 if r < 24 else 5, joint="curve")

                if r < 14 or style == 0:
                    line((.12, 0), (.7, .14), (1, 0), (.7, -.14), (.12, 0))
                elif style == 1:
                    line((.24, .14), (.47, .09), (.74, .29), (.83, .21), (.64, .06),
                         (.98, .06), (1, -.06), (.64, -.06), (.83, -.21), (.74, -.29),
                         (.47, -.09), (.24, -.14))
                    line((.24, .14), (0, .28))
                elif style == 2:
                    line((.14, 0), (.46, .27), (.81, .12), (.94, 0), (.81, -.12),
                         (.46, -.27), (.14, 0))
                    line((.37, 0), (.55, .09), (.72, 0), (.55, -.09), (.37, 0))
                else:
                    line((.16, 0), (.97, 0))
                    for a in (.33, .57, .76):
                        line((a + .17, .18), (a, 0), (a + .17, -.18))
                    if style == 3:
                        dot(x + c, y + b, r * .05, ink)
                    else:
                        line((.32, 0), (.24, .14), (.16, .277))
            dot(x, y, r * .13, ink)
    image = Image.composite(Image.new("RGB", bg.size, SNOW_INK), bg,
                            mask.resize(bg.size, Image.Resampling.LANCZOS))
    buf = io.BytesIO()
    image.convert("RGBA").save(buf, "PNG")
    return r"MainPanel\winter_chat.png", buf.getvalue()


def dark_aqua_images():
    def png(im):
        buf = io.BytesIO()
        im.save(buf, "PNG")
        return buf.getvalue()

    panel = Image.new("RGBA", (8, 512))
    draw = ImageDraw.Draw(panel)
    for y in range(512):
        draw.line((0, y, 7, y),
                  fill=tuple(round(a + (b - a) * y / 511)
                             for a, b in zip(PANEL_TOP, PANEL_BOTTOM)))
    im = Image.new("RGBA", (384, 384))
    ImageDraw.Draw(im).rounded_rectangle((32, 12, 351, 371), radius=92, fill=SELECTED_FILL)
    header = bytes.fromhex("54474600000000000000000001000100240000004e494e4510000000") + \
        __import__("struct").pack("<4H", 21, 21, 21, 21)
    return [(r"MainPanel\aqua_panel.png", png(panel)),
            (r"MainPanel\aqua_selected.gft",
             header + png(im.resize((48, 48), Image.Resampling.LANCZOS)))]


def dark_diagonal():
    """Mirror make_classic.diagonal() with the night palette assets."""
    root = Path(DARK_SRC)
    art = dark_diagonal_art()
    source = root / "Xtml/UIMgr/mainpanelfacadeframe.xml_FacadeMgrWin.gmd"
    template = tree._find_path(tree.parse(source.read_bytes()),
                               "FacadeMgrWin/children/SkinSettingBtn/properties/pushedBackground".split("/"))[0][1]
    title = art.crop((139, 0, 1378, 30))
    assets = {}
    for name, image in (("frame", art.crop((0, 0, 60, 853))), ("title", title)):
        buf = io.BytesIO()
        image.save(buf, "PNG")
        assets[name] = ("MainPanel\\classic_" + name + ".png", buf.getvalue())

    for page, chain, name in [
        ("UnifyPanel", "properties/background", "frame"),
        ("RecentPage", "children/RecentPageDockPanel/children/2/properties/paddingDraw", "title"),
        ("RelationPage", "children/1/children/2/properties/paddingDraw", "title"),
    ]:
        path = root / ("Xtml/MainFrame/unify.xml_" + page + ".gmd")
        records = tree.parse(path.read_bytes())
        [(_, brush)] = tree._find_path(records, [page] + chain.split("/"))
        if [r.name for r in brush.value] != ["iid", "properties"]:
            # after gmdark the brush may still be the plain clrFrom variant -> swap it
            brush.value = deepcopy(template.value)
        brush.value = deepcopy(template.value)
        [(_, file)] = tree._find_path(brush.value, ["properties", "file"])
        if file.kind != 1 or len(brush.value[1].value) != 1:
            raise ValueError("Unexpected TIM texture format")
        file.value = tree.make_file_record("file", "platformres:" + assets[name][0]).value
        if page == "RecentPage":
            mc.list_title(records)
        if page == "UnifyPanel":
            panels = [page, "children", "UnifyPanel_TopFrame", "children"]
            left = tree._find_path(records, panels + ["UnifyLeftPanel", "properties"])[0][1].value
            if not any(r.name == "background" for r in left):
                left.append(deepcopy(brush))
                left[0].kind = len(left)
            nav = next(r for r in left if r.name == "background")
            nav.value = deepcopy(brush.value)
            original = rdb.read_items(os.path.join(ROOT, "backup", "Xtml.rdb.orig"))[0]
            pristine = next(i["data"] for i in original
                            if i["name"].endswith("unify.xml_UnifyPanel.gmd"))
            brush.value = tree._find_path(tree.parse(pristine),
                                          [page, "properties", "background"])[0][1].value
        data = tree.serialize(records)
        tree.parse(data)
        path.write_bytes(data)

    Path(mc.GMD).write_bytes(mc.snow_layout(Path(mc.GMD).read_bytes(), template))
    for key in mc.AQUA:
        path = root / key
        path.write_bytes(mc.aqua_patch(key, path.read_bytes(), template))
    return list(assets.values()) + [dark_snow_texture()] + dark_aqua_images()


def apply_dark_design():
    _set_module_src(DARK_SRC)
    mc.INCOMING = BUBBLE_IN
    mc.OUTGOING = BUBBLE_OUT
    print("bubbles redrawn:", mc.apply_bubbles())
    print("avatar covers replaced:", mc.apply_avatar_masks())
    mc.list_icons()
    mc.muted_badges_dark = None  # (muted badges handled below with dark tint)
    _muted_badges_dark()
    mc.send_colors()
    extra = dark_diagonal()
    return extra


def _muted_badges_dark():
    from pathlib import Path as P
    import skinpatch
    root = P(DARK_SRC) / "Res/SessionPanel"
    for path in root.glob("unreadmsgbkg_grey*"):
        if path.suffix.lower() not in (".png", ".gft"):
            continue
        data = path.read_bytes()
        header, payload = skinpatch.gft_split(data)
        image = Image.open(io.BytesIO(payload or data)).convert("RGBA")
        alpha = image.getchannel("A")
        peak = alpha.getextrema()[1]
        if not peak:
            raise ValueError(path)
        tint = Image.new("RGBA", image.size, BADGE_RGB)
        tint.putalpha(alpha.point(lambda a: round(a * 255 / peak)))
        buf = io.BytesIO()
        tint.save(buf, "PNG")
        path.write_bytes((header or b"") + buf.getvalue())


def build(extra):
    os.makedirs(OUT, exist_ok=True)
    for name, bak in [("Default", "Default.rdb.orig"), ("Res", "Res.rdb.orig"),
                      ("Xtml", "Xtml.rdb.orig")]:
        rdb.cmd_pack(os.path.join(DARK_SRC, name), os.path.join(OUT, name + ".rdb"),
                     os.path.join(ROOT, "backup", bak),
                     extra=extra if name == "Res" else None)
        print("packed", name + ".rdb")


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-pack", action="store_true")
    ap.add_argument("--reuse-base", action="store_true",
                    help="skip base pipeline and only apply design to existing src_dark")
    a = ap.parse_args()
    if not a.reuse_base:
        build_dark_base()
    extra = apply_dark_design()
    if not a.no_pack:
        build(extra)


if __name__ == "__main__":
    main()
