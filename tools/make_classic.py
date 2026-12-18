#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""make_classic.py - build the "classic light" TIM resources.

Changes applied on top of the ORIGINAL (pristine) unpacked resources:
  1. Chat bubbles  (Res/appframework/misc/bubble/0/*.png)
     - no tail, plain rounded rectangle
     - incoming  : light gray   (240,240,240)
     - outgoing  : classic blue (30,159,255)
  2. Chat content background (Xtml/chatframe/newchatframe_tim.xml_ChatFrameContent.gmd)
     - ice-blue gradient with snow crystals
  3. Diagonal blue skin from diagonal.png, over classic fallback surfaces:
     - MainPanelContainer / MainPanel_TabCtrl color skins : white -> classic blue
     - Xtml/mainframe/mainpanel.xml_mainpanel.gmd         : clrFrom white -> blue
     - Default/chatframe_window.gmd                        : F5F6F7 title bar -> blue

Usage:
    python make_classic.py            # apply to ../src_light
    python make_classic.py --revert   # restore bubble pngs + gmd from ../backup

It expects the original rdb files to be unpacked in ../src_light (Default, Res, Xtml).
"""
import argparse
import glob
import io
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw  # noqa: E402

import gmdscan  # noqa: E402
import rdb  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, "src_light")
OUT = os.path.join(ROOT, "out_classic")
BUBBLE_DIR = os.path.join(SRC, "Res", "appframework", "misc", "bubble", "0")
GMD = os.path.join(SRC, "Xtml", "chatframe", "newchatframe_tim.xml_ChatFrameContent.gmd")

INCOMING = (240, 240, 240, 255)
OUTGOING = (30, 159, 255, 255)
OLD_BG = 0xFFF5F6F7   # stored little-endian as B,G,R,A bytes
NEW_BG = 0xFFFFFFFF

# Classic TIM blue sampled from the old 2017 top bar (#2B96EC).
# gmd colour records are stored as u32 0xAARRGGBB (bytes BB GG RR AA little-endian).
CLASSIC_BLUE = 0xFF2B96EC
BLUE_TARGETS = [
    ("Default/MainPanelContainer_ColorSkin_Background.gmd", 0xFFFFFFFF),
    ("Default/MainPanelContainer_PicSkin_Background.gmd", 0xFFFFFFFF),
    ("Default/MainPanel_TabCtrl_ColorSkin_Background.gmd", 0xFFFFFFFF),
    ("Default/MainPanel_TabCtrl_PicSkin_Background.gmd", 0xFFFFFFFF),
    ("Xtml/mainframe/mainpanel.xml_mainpanel.gmd", 0xFFFFFFFF),
    ("Default/chatframe_window.gmd", 0xFFF5F6F7),
    # Xtml new-UI pages: UnifyPanel = main container (left nav strip),
    # RecentPage / RelationPage = conversation/contact pages incl. top bar
    ("Xtml/mainframe/unify.xml_UnifyPanel.gmd", 0xFFFFFFFF),
    ("Xtml/mainframe/unify.xml_RecentPage.gmd", 0xFFF5F6F7),
    ("Xtml/mainframe/unify.xml_RelationPage.gmd", 0xFFF5F6F7),
]
BLUE_RGB = (43, 150, 236)
BLUE_IMAGE_TARGETS = [
    "Res/skinmgr/defaultskins/main_bkg.gft",
    "Default/mainpanel/MainPanelContainer_ColorSkin_Background.gft",
    "Default/mainpanel/MainPanelContainer_PicSkin_Background.gft",
    "Default/mainpanel/MainPanel_TabCtrl_ColorSkin_Background.gft",
    "Default/mainpanel/MainPanel_TabCtrl_PicSkin_Background.gft",
    "Default/mainpanel/MainBottomArea_ColorSkin_Background.gft",
    "Default/mainpanel/MainBottomArea_PicSkin_Background.gft",
]


def bubble(color, side, size=40, radius=8, top=6, bottom=34, ss=8):
    """Flat rounded bubble with a small tail pointing at the avatar side.
    side='left'  -> tail tip at x=0   (incoming messages, avatar on the left)
    side='right' -> tail tip at x=40  (outgoing messages, avatar on the right)
    Body occupies y 6..34 (28px, slimmer than the 40px original canvas);
    the 8px-wide tail sits at y 14..26, tip at the vertical middle (y=20)."""
    W = H = size * ss
    big = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    if side == "left":
        bx0, bx1 = 8, 35
        pts = [(bx0 * ss, 14 * ss), (0, 20 * ss), (bx0 * ss, 26 * ss)]
    else:
        bx0, bx1 = 5, 32
        pts = [(bx1 * ss, 14 * ss), (40 * ss, 20 * ss), (bx1 * ss, 26 * ss)]
    d.rounded_rectangle((bx0 * ss, top * ss, bx1 * ss, bottom * ss),
                        radius=radius * ss, fill=color)
    d.polygon(pts, fill=color)
    return big.resize((size, size), Image.LANCZOS)


def apply_bubbles():
    n = 0
    for path in sorted(glob.glob(os.path.join(BUBBLE_DIR, "*.png"))):
        name = os.path.basename(path)
        if name.startswith("aio_friend_"):
            img = bubble(INCOMING, "left")
        elif name.startswith("aio_user_"):
            img = bubble(OUTGOING, "right")
        else:
            continue  # aio_sys_bg.png is the system-message background, keep it
        img.save(path, optimize=True)
        n += 1
    return n


def patch_bg(new_value):
    """Rewrite every clrFrom colour value equal to OLD_BG inside the gmd."""
    buf = bytearray(open(GMD, "rb").read())
    hits = 0
    for r in gmdscan.scan(bytes(buf)):
        if r.get("text") != "clrFrom":
            continue
        off = r["offset"] + r["size"]
        if off + 8 > len(buf):
            continue
        if struct.unpack_from("<I", buf, off)[0] != 4:
            continue
        if struct.unpack_from("<I", buf, off + 4)[0] != OLD_BG and \
           struct.unpack_from("<I", buf, off + 4)[0] != new_value:
            continue
        if struct.unpack_from("<I", buf, off + 4)[0] == new_value:
            continue
        struct.pack_into("<I", buf, off + 4, new_value)
        hits += 1
    with open(GMD, "wb") as f:
        f.write(buf)
    return hits


def patch_clrfrom(rel_path, old_value, new_value):
    """Rewrite clrFrom colour values equal to old_value inside a gmd."""
    path = os.path.join(SRC, rel_path)
    buf = bytearray(open(path, "rb").read())
    hits = 0
    seen = set()
    for r in gmdscan.scan(bytes(buf)):
        if r.get("text") != "clrFrom":
            continue
        off = r["offset"] + r["size"] + 4
        if off in seen or off + 4 > len(buf):
            continue
        seen.add(off)
        if struct.unpack_from("<I", buf, off)[0] != old_value:
            continue
        struct.pack_into("<I", buf, off, new_value)
        hits += 1
    with open(path, "wb") as f:
        f.write(buf)
    return hits


def apply_classic_blue():
    total = 0
    for rel_path, old_value in BLUE_TARGETS:
        n = patch_clrfrom(rel_path, old_value, CLASSIC_BLUE)
        print("  blue %-58s %d" % (rel_path, n))
        total += n
    return total


def apply_blue_images():
    """Tint the white/light-gray main-panel skin bitmaps to classic blue.

    Source pixels are read from the pristine unpack (../tmp_orig if present,
    otherwise SRC itself) so re-running the script never darkens the blue
    twice.  Luminance is kept as a multiplier, alpha is preserved.
    """
    import skinpatch
    pristine = os.path.join(ROOT, "tmp_orig")
    n = 0
    for rel_path in BLUE_IMAGE_TARGETS:
        src_path = os.path.join(pristine, rel_path)
        if not os.path.exists(src_path):
            src_path = os.path.join(SRC, rel_path)
        header, png, is_gft = skinpatch.load_png_bytes(src_path, open(src_path, "rb").read())
        im = Image.open(io.BytesIO(png)).convert("RGBA")
        px = im.load()
        w, h = im.size
        for y in range(h):
            for x in range(w):
                r, g, b, a = px[x, y]
                if a == 0:
                    continue
                lum = (r * 299 + g * 587 + b * 114) / 1000.0 / 255.0
                px[x, y] = (int(round(BLUE_RGB[0] * lum)),
                            int(round(BLUE_RGB[1] * lum)),
                            int(round(BLUE_RGB[2] * lum)), a)
        buf = io.BytesIO()
        im.save(buf, format="PNG", optimize=True)
        newdata = skinpatch.gft_join(header, buf.getvalue()) if is_gft else buf.getvalue()
        dst_path = os.path.join(SRC, rel_path)
        with open(dst_path, "wb") as f:
            f.write(newdata)
        n += 1
    return n


def circle_png(size=40, ss=8):
    # Feather only the perimeter. TIM can sample the mask with nearest-neighbour.
    import math
    half = size / 2
    width = max(2.1, min(4.8, size * .068))
    def alpha(x, y):
        distance = half - math.hypot(x + .5 - half, y + .5 - half)
        t = min(1., max(0., .5 + (distance - width * .22) / width))
        return round(255 * t * t * (3 - 2 * t))
    mask = Image.new("L", (size, size))
    mask.putdata([alpha(x,y) for y in range(size) for x in range(size)])
    image = Image.new("RGBA", mask.size, "white")
    image.putalpha(mask)
    buf = io.BytesIO()
    image.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def muted_badges():
    """Tint only muted count backgrounds, preserving their nine-slice geometry."""
    from pathlib import Path
    import skinpatch
    root = Path(SRC) / "Res/SessionPanel"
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
        tint = Image.new("RGBA", image.size, (133, 213, 240))
        tint.putalpha(alpha.point(lambda a: round(a * 255 / peak)))
        buf = io.BytesIO()
        tint.save(buf, "PNG")
        path.write_bytes((header or b"") + buf.getvalue())


def list_icons():
    from pathlib import Path
    import gmd_tree as tree
    root = Path(SRC)
    mobile = root / "Res/Mobile"
    icon = Image.new("RGB", (800,800))
    draw = ImageDraw.Draw(icon)
    for y in range(800):
        t = y/799
        draw.line((0,y,799,y), fill=(round(23-3*t),round(151-46*t),round(219-22*t)))
    draw.rounded_rectangle((199,94,600,710),radius=42,fill="#F3F7FC")
    draw.rectangle((231,141,568,595),fill="#177DC6")
    for y in range(142,595):
        draw.line((232,y,567,y),fill=(21,round(145-(y-142)*.065),round(211-(y-142)*.03)))
    draw.ellipse((375,631,424,680), fill="#237AC0")
    for size, name in [(40,"Default40.png"),(80,"Default40@2x.png")]:
        pic=icon.resize((size,size),Image.Resampling.LANCZOS)
        pic.putalpha(Image.open(io.BytesIO(circle_png(size))).getchannel("A"))
        pic.save(mobile/name)
    mark = Image.new("RGBA",(144,144))
    ImageDraw.Draw(mark).polygon([(0,0),(143,0),(0,143)],fill="#13B1ED")
    for suffix in ("","_dark","_light"):
        mark.resize((12,12), Image.Resampling.LANCZOS).save(
            root / ("Res/ChatFrame/MultiTabAIO/aio_top_mark"+suffix+".png"))
    node=root/"Xtml/appframework/chatframe/chatboxtabctrl.xml_chatnode.gmd"
    rs=tree.parse(node.read_bytes())
    [(_,props)] = tree._find_path(rs,["ChatNode","children","TopMark","properties"])
    fields={r.name:r for r in props.value}
    for key,nums in (("size",(12,12)),("margin",(4,4,0,0))):
        raw=struct.pack("<"+"i"*len(nums),*nums)
        fields[key].value=tree._xor(raw,255^len(raw))
    fields["colorize"].value=struct.pack("<I",0)
    def put(group,key,tag,value):
        field=next((r for r in group if r.name==key),None)
        if field is None:
            raw=tree._encode_name(key)[1]
            group.append(tree.Rec(False,tag,None,None,tag,raw,key,value))
            group[0].kind=len(group)
        else:
            field.value=value
    # Bind directly on the native conditional marker, above the content panel.
    put(props.value,"file",8,tree.make_file_record("file",r"platformres:ChatFrame\MultiTabAIO\aio_top_mark.png").value)
    put(props.value,"zOrder",7,struct.pack("<i",10))
    put(props.value,"smooth",7,struct.pack("<i",3))
    path="ChatNode/children/3/children/1/children/HeadImage/properties"
    [(_,head)]=tree._find_path(rs,path.split("/"))
    put(head.value,"smooth",7,struct.pack("<i",3))
    node.write_bytes(tree.serialize(rs))


def apply_avatar_masks():
    """Replace every rounded-square head cover in Res/appframework/misc with a
    full circle: HeadCover.png / headcover.gft and the pic variants
    HeadCover_pic.gft (40px) / HeadCover_pic@2x.gft (80px)."""
    import skinpatch
    misc = os.path.join(SRC, "Res", "appframework", "misc")
    png40 = circle_png(50)
    with open(os.path.join(misc, "HeadCover.png"), "wb") as f:
        f.write(png40)
    for name, png in (("headcover.gft", png40),
                      ("HeadCover_pic.gft", png40),
                      ("HeadCover_pic@2x.gft", circle_png(100))):
        p = os.path.join(misc, name)
        # Native size-specific TIM masks have no nine-slice insets.
        sample = os.path.join(misc, "HeadCover", "40.gft")
        head, _ = skinpatch.gft_split(open(sample, "rb").read())
        if len(head) != 20 or b"NINE" in head:
            raise ValueError("Unexpected TIM mask header")
        with open(p, "wb") as f:
            f.write(skinpatch.gft_join(head, png))
    count = 4
    from pathlib import Path
    for path in (Path(misc)/"HeadCover").glob("*.gft"):
        if path.stem.isdecimal():
            h, _ = skinpatch.gft_split(path.read_bytes())
            path.write_bytes(skinpatch.gft_join(h,circle_png(int(path.stem))))
            count += 1
    return count


def send_colors():
    from pathlib import Path
    import gmd_tree as tree
    from copy import deepcopy
    root = Path(SRC) / "Default"
    source = tree.parse((root / "MetroButton.gmd").read_bytes())
    props = tree._find_path(source, ["MetroButton","properties","configProp"])[0][1].value
    shades = {"defaultNormalColor": OUTGOING[:3], "defaultHighlightColor": (53,170,255),
              "defaultPushedColor": (19,138,228)}
    for name in ("MetroButton_SendBtn", "MetroButton_DropBtn"):
        path = root / (name + ".gmd")
        rs = tree.parse(path.read_bytes())
        dest = tree._find_path(rs, [name,"properties","configProp"])[0][1].value
        for key, rgb in shades.items():
            rec = next((r for r in dest if r.name == key), None)
            if rec is None:
                rec = deepcopy(next(r for r in props if r.name == key))
                dest.append(rec)
            rec.value = bytes((*rgb[::-1],255))
        dest[0].kind = len(dest)
        path.write_bytes(tree.serialize(rs))


def list_title(records):
    """Paint only the top 24 logical pixels, without shifting the search box."""
    import gmd_tree as tree
    from copy import deepcopy
    base = "RecentPage/children/RecentPageDockPanel/children/".split("/")[:-1]
    def get(items, path):
        return tree._find_path(items, path.split("/"))[0][1]
    panels = tree._find_path(records, base)[0][1].value
    layers = get(panels, "RecentPageLeftPanel/properties/paddingDraw/children").value
    if [r.name for r in layers] not in (["1"], ["1", "2"]):
        raise ValueError("Unexpected list decoration")
    strip = deepcopy(layers[0])
    strip.full = False
    strip.name = "2"
    strip.name_raw = tree._encode_name("2")[1]
    attach = get(strip.value, "attachParam")
    attach.value[0].value = tree.make_file_record("anchor","TOPLEFT,RIGHT").value
    pad = get(panels, "2/properties/padding").value
    height = struct.unpack("<4i", tree._xor(pad, 0xef))[1]
    attach.value[1].value = tree._xor(struct.pack("<ii", 0, height), 0xf7)
    strip.value = deepcopy(get(panels, "2/properties/paddingDraw").value) + [attach]
    strip.value[0].kind = 3
    layers[1:] = [strip]
    layers[0].kind = 2


def snow_texture():
    import random, math
    rng = random.Random(521)
    w,h,s = 1200,800,4
    bg = Image.new("RGB",(2,2))
    bg.putdata([(196,229,228),(191,194,241),(155,218,252),(138,177,246)])
    # Stretch edge-to-edge, without clamping the outer quarters of the gradient.
    bg = bg.resize((w*2,h*2),Image.Resampling.BILINEAR).crop((600,400,1800,1200))
    mask = Image.new("L",(w*s,h*s))
    d = ImageDraw.Draw(mask)
    def dot(x,y,r,ink,fill=False):
        d.ellipse(((x-r)*s,(y-r)*s,(x+r)*s,(y+r)*s),
                  outline=ink,width=4,fill=ink if fill else None)
    cells=[]
    for lo,hi,n in [(30,51,230),(14,29,550),(6,14,950),(1,3,3200)]:
        for _ in range(n):
            x,y,r=rng.uniform(-8,w+8),rng.uniform(-8,h+8),rng.uniform(lo,hi)
            if any((x-u)**2+(y-v)**2<(r+a+3)**2 for u,v,a in cells):continue
            cells.append((x,y,r))
            ink=rng.randint(35,53)
            if r<4:
                dot(x,y,r,ink,r<1.7)
                continue
            style=rng.randrange(5)
            count=6 if r>14 or style!=1 else 4
            angle=rng.random()*math.pi
            for k in range(count):
                t=angle+2*math.pi*k/count
                c,b=math.cos(t)*r,math.sin(t)*r
                def line(*points):
                    d.line([((x+c*u-b*v)*s,(y+b*u+c*v)*s) for u,v in points],
                           fill=ink,width=4 if r<24 else 5,joint="curve")
                if r<14 or style==0:
                    line((.12,0),(.7,.14),(1,0),(.7,-.14),(.12,0))
                elif style==1:
                    line((.24,.14),(.47,.09),(.74,.29),(.83,.21),(.64,.06),
                         (.98,.06),(1,-.06),(.64,-.06),(.83,-.21),(.74,-.29),(.47,-.09),(.24,-.14))
                    line((.24,.14),(0,.28))
                elif style==2:
                    line((.14,0),(.46,.27),(.81,.12),(.94,0),(.81,-.12),(.46,-.27),(.14,0))
                    line((.37,0),(.55,.09),(.72,0),(.55,-.09),(.37,0))
                else:
                    line((.16,0),(.97,0))
                    for a in (.33,.57,.76):
                        line((a+.17,.18),(a,0),(a+.17,-.18))
                    if style==3:dot(x+c,y+b,r*.05,ink)
                    else:line((.32,0),(.24,.14),(.16,.277))
            dot(x,y,r*.13,ink)
    image=Image.composite(Image.new("RGB",bg.size,(28,101,173)),bg,
                          mask.resize(bg.size,Image.Resampling.LANCZOS))
    buf=io.BytesIO()
    image.convert("RGBA").save(buf,"PNG")
    return r"MainPanel\winter_chat.png",buf.getvalue()


def snow_layout(data,template):
    import gmd_tree as tree
    from copy import deepcopy
    rs=tree.parse(data)
    brush=tree._find_path(rs,["ChatFrameContent","properties","background"])[0][1]
    brush.value=deepcopy(template.value)
    file=tree._find_path(brush.value,["properties","file"])[0][1]
    file.value=tree.make_file_record("file",r"platformres:MainPanel\winter_chat.png").value
    return tree.serialize(rs)


AQUA = {
    r"Xtml\MainFrame\unify.xml_RecentPage.gmd": "RecentPage/children/RecentPageDockPanel/children/RecentPageLeftPanel/properties",
    r"Xtml\appframework\chatframe\afsidebar.xml_afsidebarctrl.gmd": "AFSidebarCtrl/properties",
    r"Xtml\appframework\chatframe\afsidebar.xml_grouppluginpanel.gmd": "GroupPluginPanel/children/GroupPluginFrame/properties",
    r"Default\tabnode_selected.gmd": "TabNode_Selected/properties/configProp",
}

def aqua_patch(key,data,template):
    import gmd_tree as g
    from copy import deepcopy
    rs=g.parse(data)
    def get(nodes,path):
        return g._find_path(nodes,path.split("/"))[0][1]
    props=get(rs,AQUA[key]).value
    if "grouppluginpanel" in key:
        get(rs,"GroupPluginPanel/properties/itemData/bSidebarBkgTransparent").value=g.make_file_record("v","false").value
    selected=key.startswith("Default")
    file="aqua_selected.gft" if selected else "aqua_panel.png"
    brush=next((r for r in props if r.name=="background"),None)
    if brush is None:
        brush=deepcopy(template)
        brush.full=False
        brush.name="background"
        brush.name_raw=g._encode_name(brush.name)[1]
        props.append(brush)
        props[0].kind=len(props)
    brush.value=deepcopy(template.value)
    get(brush.value,"properties/file").value=g.make_file_record("file","platformres:MainPanel\\"+file).value
    return g.serialize(rs)


def aqua_images():
    def png(im):
        b=io.BytesIO()
        im.save(b,"PNG")
        return b.getvalue()
    panel=Image.new("RGBA",(8,512))
    draw=ImageDraw.Draw(panel)
    for y in range(512):
        draw.line((0,y,7,y),fill=tuple(round(a+(b-a)*y/511) for a,b in zip((225,247,244),(219,244,255))))
    im=Image.new("RGBA",(384,384))
    ImageDraw.Draw(im).rounded_rectangle((32,12,351,371),radius=92,fill="#3B93BC")
    header=bytes.fromhex("54474600000000000000000001000100240000004e494e4510000000")+struct.pack("<4H",21,21,21,21)
    return [(r"MainPanel\aqua_panel.png",png(panel)),(r"MainPanel\aqua_selected.gft",header+png(im.resize((48,48),Image.Resampling.LANCZOS)))]


def diagonal():
    """Use TIM's existing single-file texture brush, including its native IID."""
    import gmd_tree as tree
    from copy import deepcopy
    from pathlib import Path
    root = Path(SRC)
    art = Image.open(Path(HERE) / "diagonal.png").convert("RGBA")
    if art.size != (1378, 853):
        raise ValueError("Expected 1378x853 background")
    source = root / "Xtml/UIMgr/mainpanelfacadeframe.xml_FacadeMgrWin.gmd"
    template = tree._find_path(tree.parse(source.read_bytes()),
        "FacadeMgrWin/children/SkinSettingBtn/properties/pushedBackground".split("/"))[0][1]
    # Only the navigation column needs the frame. The title is a separate brush.
    title = art.crop((139, 0, 1378, 30))
    assets = {}
    for name, image in (("frame", art.crop((0,0,60,853))), ("title", title)):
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
            raise ValueError(page)
        brush.value = deepcopy(template.value)
        [(_, file)] = tree._find_path(brush.value, ["properties", "file"])
        if file.kind != 1 or len(brush.value[1].value) != 1:
            raise ValueError("Unexpected TIM texture format")
        file.value = tree.make_file_record("file", "platformres:" + assets[name][0]).value
        if page == "RecentPage":
            list_title(records)
        if page == "UnifyPanel":
            # Clip the artwork to the actual navigation panel at every DPI.
            panels = [page,"children","UnifyPanel_TopFrame","children"]
            left = tree._find_path(records, panels+["UnifyLeftPanel","properties"])[0][1].value
            if not any(r.name == "background" for r in left):
                left.append(deepcopy(brush))
                left[0].kind = len(left)
            nav = next(r for r in left if r.name == "background")
            nav.value = deepcopy(brush.value)
            original = rdb.read_items(os.path.join(ROOT,"backup","Xtml.rdb.orig"))[0]
            pristine = next(i["data"] for i in original if i["name"].endswith("unify.xml_UnifyPanel.gmd"))
            brush.value = tree._find_path(tree.parse(pristine), [page,"properties","background"])[0][1].value
        data = tree.serialize(records)
        tree.parse(data)
        path.write_bytes(data)
    Path(GMD).write_bytes(snow_layout(Path(GMD).read_bytes(),template))
    for key in AQUA:
        path=root/key
        path.write_bytes(aqua_patch(key,path.read_bytes(),template))
    return list(assets.values()) + [snow_texture()] + aqua_images()


def build(extra=None):
    os.makedirs(OUT, exist_ok=True)
    pairs = [("Default", "Default.rdb.orig"), ("Res", "Res.rdb.orig"), ("Xtml", "Xtml.rdb.orig")]
    for name, bak in pairs:
        rdb.cmd_pack(os.path.join(SRC, name), os.path.join(OUT, name + ".rdb"),
                 os.path.join(ROOT, "backup", bak), extra=extra if name == "Res" else None)
        print("packed", name + ".rdb")


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--revert", action="store_true")
    ap.add_argument("--no-pack", action="store_true")
    a = ap.parse_args()
    if a.revert:
        # exact restore: re-unpack the pristine backups over src_light
        for name, bak in [("Default", "Default.rdb.orig"), ("Res", "Res.rdb.orig"), ("Xtml", "Xtml.rdb.orig")]:
            rdb.cmd_unpack(os.path.join(ROOT, "backup", bak), os.path.join(SRC, name))
        print("src_light restored from pristine backups")
        if not a.no_pack:
            build()
        return
    else:
        n = apply_bubbles()
        print("bubbles redrawn:", n)
        print("background colour patched in", patch_bg(NEW_BG), "records")
        print("classic blue surfaces patched:", apply_classic_blue())
        print("classic blue skin bitmaps tinted:", apply_blue_images())
        print("avatar covers replaced:", apply_avatar_masks())
        list_icons()
        muted_badges()
        send_colors()
        extra = diagonal()
    if not a.no_pack:
        build(extra)


if __name__ == "__main__":
    main()
