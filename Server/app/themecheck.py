"""Checks and cleans a creator's theme (ToDo item 11) before it is saved.

A theme is data, never code: a built-in set to start from, a font from a safe list, colors, cloud/route/range styles,
and SVG pictures for a fixed list (map background, star, colony, fleet, entry, eight ships, five emblems, four
planets). Every picture is parsed and rebuilt from an allow-list of SVG elements and attributes: no scripts, no
event handlers, no style sheets, no links or outside files (only `url(#id)` and `href="#id"` inside the picture), no
DOCTYPE or entities. Ids are renamed so pictures cannot clash. The browser only ever draws the cleaned copy.

`check(d)` returns {"ok", "errors", "warnings", "theme"}: errors stop a save, warnings say what was dropped.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from hashlib import sha1
from xml.sax.saxutils import escape, quoteattr

FORMAT = 1
BASES = ("minimal", "hitech", "retro", "parchment")
FONTS = {          # the safe list: CSS font stacks of fonts already on the reader's device (no downloads)
    "sans": "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif",
    "serif": "Georgia, 'Palatino Linotype', 'Book Antiqua', 'DejaVu Serif', serif",
    "mono": "'DejaVu Sans Mono', Consolas, Menlo, monospace",
    "rounded": "'Trebuchet MS', Verdana, 'DejaVu Sans', sans-serif",
    "typewriter": "'Courier New', Courier, 'Nimbus Mono PS', monospace",
    "condensed": "'Arial Narrow', 'Roboto Condensed', 'DejaVu Sans Condensed', sans-serif",
}
UI_KEYS = ("bg", "panel", "border", "text", "muted", "accent", "ok", "err", "button", "buttonText")
STAR_KEYS = ("blue", "green", "yellow", "orange", "red")
PLAYER_KEYS = ("beavers", "bwbach", "alp", "badgers", "human")
SHIPS = ("scout", "corvette", "cruiser", "dreadnought", "transport", "patrol_boat", "gunboat", "monitor")
PLANETS = ("terran", "sub_terran", "minimal_terran", "barren")
PICTURES = (("background", "star", "colony", "fleet", "entry") + tuple(f"ship_{s}" for s in SHIPS)
            + tuple(f"emblem_{r}" for r in PLAYER_KEYS) + tuple(f"planet_{p}" for p in PLANETS))
SMALL = ("star", "colony", "fleet", "entry")       # drawn many times on the map: kept small
MAX_PICTURE, MAX_SMALL, MAX_THEME = 24_000, 6_000, 400_000      # bytes
MAX_ELEMENTS, MAX_DEPTH, MAX_FILTERS = 400, 24, 6

HEX = re.compile(r"^#(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
DASH = re.compile(r"^(?:none|[0-9.]+(?:[ ,]+[0-9.]+){0,7})$")
SVG_NS = "http://www.w3.org/2000/svg"
XLINK = "http://www.w3.org/1999/xlink"

TAGS = {"svg", "g", "defs", "title", "desc", "path", "circle", "ellipse", "rect", "line", "polyline", "polygon", "text",
        "tspan", "linearGradient", "radialGradient", "stop", "clipPath", "mask", "pattern", "filter", "feGaussianBlur",
        "feOffset", "feMerge", "feMergeNode", "feColorMatrix", "feBlend", "feFlood", "feComposite", "feMorphology",
        "feTurbulence", "feDropShadow"}
TEXT_TAGS = {"text", "tspan", "title", "desc"}
ATTRS = {"id", "transform", "d", "x", "y", "x1", "y1", "x2", "y2", "cx", "cy", "r", "rx", "ry", "fx", "fy", "fr", "width",
         "height", "points", "fill", "fill-opacity", "fill-rule", "stroke", "stroke-width", "stroke-opacity",
         "stroke-linecap", "stroke-linejoin", "stroke-dasharray", "stroke-dashoffset", "stroke-miterlimit", "opacity",
         "color", "stop-color", "stop-opacity", "offset", "gradientUnits", "gradientTransform", "spreadMethod",
         "patternUnits", "patternContentUnits", "patternTransform", "viewBox", "preserveAspectRatio", "clip-path",
         "clip-rule", "clipPathUnits", "mask", "maskUnits", "maskContentUnits", "filter", "filterUnits",
         "primitiveUnits", "stdDeviation", "in", "in2", "result", "mode", "operator", "k1", "k2", "k3", "k4", "values",
         "type", "baseFrequency", "numOctaves", "seed", "stitchTiles", "dx", "dy", "flood-color", "flood-opacity",
         "radius", "font-size", "font-family", "font-weight", "font-style", "text-anchor", "dominant-baseline",
         "letter-spacing", "visibility", "display", "vector-effect", "paint-order", "pathLength", "href"}
LINKABLE = {"linearGradient", "radialGradient", "pattern"}      # may point (href="#id") at another of the picture's
URL_REF = re.compile(r"url\(\s*#([A-Za-z_][\w.\-]*)\s*\)")
BAD_VALUE = re.compile(r"javascript|vbscript|data:|expression|@import|[<>&\\]|url\((?!\s*#)", re.I)
NUM = re.compile(r"^-?[0-9.]+$")


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


class PictureError(ValueError):
    pass


def clean_svg(text: str, key: str, prefix: str) -> tuple[str, list[str]]:
    """The picture rebuilt from the allow-list, as `<svg xmlns=... viewBox="...">...</svg>`. Returns (svg, notes on
    what was dropped). Raises PictureError when it cannot be used."""
    limit = MAX_SMALL if key in SMALL else MAX_PICTURE
    if not isinstance(text, str) or not text.strip():
        raise PictureError("empty")
    if len(text) > limit * 3:
        raise PictureError(f"too big ({len(text) // 1000} kB before cleaning; at most {limit // 1000} kB after)")
    if re.search(r"<!(DOCTYPE|ENTITY)|<\?xml-stylesheet", text, re.I):
        raise PictureError("DOCTYPE, entities and style sheets are not allowed")
    try:
        root = ET.fromstring(text.strip())
    except ET.ParseError as e:
        raise PictureError(f"not valid SVG ({e})") from None
    if _local(root.tag) != "svg":
        raise PictureError("the file is not an SVG picture")
    notes: set[str] = set()
    ids: dict[str, str] = {}
    count = filters = 0

    for el in root.iter():                                  # ids first, so references can be renamed
        v = el.get("id")
        if v and re.fullmatch(r"[A-Za-z_][\w.\-]{0,60}", v):
            ids[v] = f"{prefix}{len(ids)}"

    def value(tag: str, name: str, v: str) -> str | None:
        v = v.strip()
        if len(v) > (20_000 if name in ("d", "points", "values") else 400):
            notes.add(f"a too-long {name}")
            return None
        if name == "href":
            if tag in LINKABLE and v.startswith("#") and v[1:] in ids:
                return "#" + ids[v[1:]]
            notes.add("links")
            return None
        if BAD_VALUE.search(v):
            notes.add(f"unsafe values ({name})")
            return None
        if "url(" in v:
            if any(m not in ids for m in URL_REF.findall(v)):
                notes.add("references to things outside the picture")
                return None
            v = URL_REF.sub(lambda m: f"url(#{ids[m.group(1)]})", v)
        if name == "id":
            return ids.get(v)
        if name == "numOctaves" and NUM.match(v) and float(v) > 4:
            return "4"
        return v

    def build(el: ET.Element, depth: int) -> str:
        nonlocal count, filters
        tag = _local(el.tag)
        if el.tag.startswith("{") and not el.tag.startswith("{" + SVG_NS):
            notes.add(f"<{tag}> (not SVG)")
            return ""
        if tag not in TAGS or (tag == "svg" and depth):
            notes.add(f"<{tag}>")
            return ""
        count += 1
        filters += tag == "filter"
        if count > MAX_ELEMENTS or depth > MAX_DEPTH or filters > MAX_FILTERS:
            raise PictureError(f"too complex (at most {MAX_ELEMENTS} parts, {MAX_FILTERS} filters)")
        attrs = attrs_of(el, tag, depth)
        inner = ""
        if tag in TEXT_TAGS and el.text and el.text.strip():
            inner += escape(el.text.strip()[:200])
        for ch in el:
            inner += build(ch, depth + 1)
            if tag in TEXT_TAGS and ch.tail and ch.tail.strip():
                inner += escape(ch.tail.strip()[:200])
        return f"<{tag}{attrs}>{inner}</{tag}>" if depth else inner

    def attrs_of(el: ET.Element, tag: str, depth: int) -> str:
        attrs = []
        for raw, v in el.attrib.items():
            name = _local(raw)
            if raw.startswith("{") and not raw.startswith("{" + XLINK):
                notes.add(f"the attribute {name}")
                continue
            if name.lower().startswith("on") or name == "style" or name == "class":
                notes.add("scripts and styles" if name.lower().startswith("on") else f"the attribute {name}")
                continue
            if name not in ATTRS or (depth == 0 and name in ("viewBox", "width", "height", "x", "y")):
                if name not in ("viewBox", "width", "height", "x", "y", "version", "baseProfile"):
                    notes.add(f"the attribute {name}")
                continue
            if name == "font-family" and not re.fullmatch(r"[A-Za-z ,'\-]{1,80}", v):
                notes.add("a font")
                continue
            out = value(tag, name, v)
            if out is not None:
                attrs.append(f" {name}={quoteattr(out)}")
        return "".join(attrs)

    body = build(root, 0)
    root_attrs = attrs_of(root, "svg", 0)
    vb = root.get("viewBox")
    if vb:
        parts = re.split(r"[ ,]+", vb.strip())
    else:
        w, h = (re.sub(r"px$", "", root.get(k, "")) for k in ("width", "height"))
        parts = ["0", "0", w, h]
    if len(parts) != 4 or not all(NUM.match(p) for p in parts) or float(parts[2]) <= 0 or float(parts[3]) <= 0:
        raise PictureError("needs a viewBox (or a width and height in plain numbers)")
    out = f'<svg xmlns="{SVG_NS}" viewBox="{" ".join(parts)}"{root_attrs}>{body}</svg>'
    if len(out) > limit:
        raise PictureError(f"too big after cleaning ({len(out) // 1000} kB; at most {limit // 1000} kB)")
    if not body:
        raise PictureError("nothing left to draw after cleaning")
    return out, sorted(notes)


def _color(v) -> str | None:
    return v if isinstance(v, str) and HEX.match(v.strip()) else None


def _num(v, lo: float, hi: float) -> float | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if lo <= x <= hi else None


def check(d) -> dict:
    """{"ok", "errors", "warnings", "theme"} for a theme dict."""
    errors: list[str] = []
    warnings: list[str] = []
    if not isinstance(d, dict):
        return {"ok": False, "errors": ["the file is not a theme (a JSON object is expected)"], "warnings": [], "theme": {}}
    t: dict = {"format": FORMAT, "id": str(d.get("id") or "")[:40], "name": str(d.get("name") or "").strip()[:40],
               "author": str(d.get("author") or "").strip()[:40], "description": str(d.get("description") or "").strip()[:300]}
    if not t["name"]:
        errors.append("the theme needs a name")
    base = d.get("base") or "minimal"
    if base not in BASES:
        errors.append(f"base: one of {', '.join(BASES)}")
    t["base"] = base if base in BASES else "minimal"
    font = d.get("font")
    if font is not None and font not in FONTS:
        errors.append(f"font: one of {', '.join(FONTS)}")
    t["font"] = font if font in FONTS else None
    t["light"] = bool(d.get("light", False))

    for group, keys in (("ui", UI_KEYS), ("starColors", STAR_KEYS), ("players", PLAYER_KEYS)):
        src = d.get(group) or {}
        out = {}
        if not isinstance(src, dict):
            errors.append(f"{group}: an object of colors")
            src = {}
        for k, v in src.items():
            if k not in keys:
                warnings.append(f"{group}.{k}: not used (dropped)")
            elif _color(v):
                out[k] = v.strip()
            else:
                errors.append(f"{group}.{k}: a color like #1a2b3c")
        t[group] = out

    styles = {"cloud": {"fill": "c", "fill_opacity": (0, 1), "stroke": "c", "stroke_opacity": (0, 1), "dash": "d"},
              "route": {"color": "c", "width": (0.5, 6), "dash": "d"},
              "range": {"color": "c", "opacity": (0, 1), "dash": "d"}}
    for group, spec in styles.items():
        src = d.get(group) or {}
        out = {}
        for k, v in (src.items() if isinstance(src, dict) else []):
            kind = spec.get(k)
            if kind is None:
                warnings.append(f"{group}.{k}: not used (dropped)")
            elif kind == "c":
                if _color(v):
                    out[k] = v.strip()
                else:
                    errors.append(f"{group}.{k}: a color like #1a2b3c")
            elif kind == "d":
                if isinstance(v, str) and DASH.match(v.strip()):
                    out[k] = v.strip()
                else:
                    errors.append(f"{group}.{k}: dash lengths like '6 4', or 'none'")
            else:
                x = _num(v, *kind)
                if x is None:
                    errors.append(f"{group}.{k}: a number from {kind[0]} to {kind[1]}")
                else:
                    out[k] = x
        t[group] = out

    pics = d.get("pictures") or {}
    t["pictures"] = {}
    if not isinstance(pics, dict):
        errors.append("pictures: an object of SVG pictures")
        pics = {}
    prefix = "t" + sha1(f"{t['name']}{t['id']}".encode()).hexdigest()[:6]
    for k, v in pics.items():
        if k not in PICTURES:
            warnings.append(f"picture {k}: not one of the pictures a theme can change (dropped)")
            continue
        if v in (None, ""):
            continue
        try:
            svg, notes = clean_svg(v, k, f"{prefix}{PICTURES.index(k)}_")
        except PictureError as e:
            errors.append(f"picture {k}: {e}")
            continue
        t["pictures"][k] = svg
        if notes:
            warnings.append(f"picture {k}: removed {', '.join(notes)}")
    size = sum(len(x) for x in t["pictures"].values())
    if size > MAX_THEME:
        errors.append(f"the pictures add up to {size // 1000} kB; at most {MAX_THEME // 1000} kB")
    return {"ok": not errors, "errors": errors, "warnings": warnings, "theme": t}
