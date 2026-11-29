"""Små personsymboler (svamp, sportbil, fågel, hund, hus, blomma) ritade som vektorformer."""
from PIL import Image, ImageDraw

C = {"black": (0, 0, 0, 255), "white": (255, 255, 255, 255), "red": (255, 0, 0, 255),
     "green": (0, 255, 0, 255), "blue": (0, 0, 255, 255), "yellow": (255, 255, 0, 255)}
K = 6  # översampling


def _svamp(d, col):
    # stjälk
    d.rounded_rectangle([44, 52, 76, 94], radius=8, fill=C["white"], outline=C["black"], width=5)
    # hatt
    d.pieslice([14, 10, 106, 96], 180, 360, fill=C[col], outline=C["black"], width=5)
    d.line([14, 53, 106, 53], fill=C["black"], width=5)
    for cx, cy, r in ((40, 34, 7), (64, 22, 6), (84, 38, 6)):
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=C["white"])


def _bil(d, col):
    body = [(4, 72), (6, 60), (30, 56), (52, 42), (82, 40), (104, 54), (120, 58), (120, 72)]
    d.polygon(body, fill=C[col])
    d.line(body + [body[0]], fill=C["black"], width=4)
    d.polygon([(58, 46), (80, 45), (94, 55), (48, 56)], fill=C["white"], outline=C["black"])
    d.line([(4, 50), (16, 50)], fill=C["black"], width=5)      # spoiler
    d.line([(10, 50), (10, 58)], fill=C["black"], width=4)
    for cx in (30, 96):
        d.ellipse([cx - 14, 60, cx + 14, 88], fill=C["black"])
        d.ellipse([cx - 5, 69, cx + 5, 79], fill=C["white"])


def _fagel(d, col):
    d.polygon([(10, 40), (30, 52), (12, 66)], fill=C[col], outline=C["black"])     # stjärt
    d.ellipse([22, 34, 86, 82], fill=C[col], outline=C["black"], width=5)          # kropp
    d.ellipse([66, 14, 102, 50], fill=C[col], outline=C["black"], width=5)         # huvud
    d.polygon([(100, 28), (118, 34), (100, 40)], fill=C["yellow"], outline=C["black"])  # näbb
    d.ellipse([84, 24, 92, 32], fill=C["black"])                                    # öga
    d.arc([34, 44, 70, 72], 200, 340, fill=C["black"], width=5)                     # vinge
    d.line([(50, 80), (46, 92)], fill=C["black"], width=4)
    d.line([(62, 80), (64, 92)], fill=C["black"], width=4)


def _hund(d, col):
    k = C[col]
    d.rounded_rectangle([22, 40, 92, 70], radius=14, fill=k)                        # kropp
    for x0 in (26, 42, 72, 86):
        d.rectangle([x0, 60, x0 + 8, 92], fill=k)                                   # ben
    d.line([(24, 46), (6, 26)], fill=k, width=8)                                    # svans
    d.ellipse([78, 14, 112, 46], fill=k)                                            # huvud
    d.polygon([(100, 30), (120, 34), (118, 44), (100, 42)], fill=k)                 # nos
    d.polygon([(80, 18), (72, 44), (88, 36)], fill=k)                               # öra
    d.ellipse([98, 22, 104, 28], fill=C["white"])                                   # öga


def _hus(d, col):
    d.polygon([(14, 50), (62, 10), (110, 50)], fill=C["red"], outline=C["black"])     # tak
    d.line([(14, 50), (62, 10), (110, 50), (14, 50)], fill=C["black"], width=5)
    d.rectangle([24, 50, 100, 94], fill=C[col], outline=C["black"], width=5)           # vägg
    d.rectangle([54, 64, 72, 94], fill=C["black"])                                    # dörr
    d.rectangle([32, 60, 46, 74], fill=C["white"], outline=C["black"], width=3)       # fönster
    d.rectangle([80, 60, 94, 74], fill=C["white"], outline=C["black"], width=3)
    d.rectangle([84, 16, 94, 36], fill=C["black"])                                    # skorsten


def _blomma(d, col):
    d.line([(62, 50), (62, 96)], fill=C["green"], width=7)  # stjälk
    d.polygon([(62, 82), (34, 66), (44, 88)], fill=C["green"], outline=C["black"])  # blad
    d.polygon([(62, 74), (90, 58), (80, 80)], fill=C["green"], outline=C["black"])
    for dx, dy in ((0, -22), (19, -11), (19, 11), (0, 22), (-19, 11), (-19, -11)):
        cx, cy = 62 + dx, 38 + dy
        d.ellipse([cx - 14, cy - 14, cx + 14, cy + 14], fill=C[col], outline=C["black"], width=4)  # kronblad
    d.ellipse([50, 26, 74, 50], fill=C["yellow"], outline=C["black"], width=4)  # mitt


DRAW = {"svamp": _svamp, "bil": _bil, "fagel": _fagel, "hund": _hund, "hus": _hus, "blomma": _blomma}


def ikon(kind, color, h):
    """RGBA-bild med höjden h (bredd ~1,0–1,05 × h)."""
    big = Image.new("RGBA", (124 * K, 100 * K), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    # rita i 124x100-koordinater skalat med K
    class S:
        def __getattr__(self, name):
            fn = getattr(d, name)
            def wrap(*a, **kw):
                a = [_sc(a[0])] + list(a[1:]) if a else a
                if "width" in kw:
                    kw["width"] = int(kw["width"] * K)
                if "radius" in kw:
                    kw["radius"] = kw["radius"] * K
                return fn(*a, **kw)
            return wrap
    DRAW[kind](S(), color)
    w = round(h * 1.24)
    return big.resize((w, h), Image.LANCZOS)


def _sc(v):
    if isinstance(v, (int, float)):
        return v * K
    if isinstance(v, (list, tuple)):
        if v and isinstance(v[0], (list, tuple)):
            return [tuple(c * K for c in p) for p in v]
        return [c * K for c in v]
    return v


def paste(img, kind, color, cx, cy, h):
    """Klistra in symbolen centrerad på (cx, cy). Hårda kanter så att e-ink-färgerna hålls rena."""
    ic = ikon(kind, color, h)
    a = ic.getchannel("A").point(lambda v: 255 if v > 110 else 0)
    ic.putalpha(a)
    img.paste(ic.convert("RGB"), (round(cx - ic.width / 2), round(cy - ic.height / 2)), a)
    return ic.width
