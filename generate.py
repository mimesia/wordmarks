#!/usr/bin/env python3
"""Generate path-only Mimesia SVG wordmarks from a locally licensed variable font.

Install: python -m pip install -r requirements.txt
Run:     python generate.py "fonts/MyriadVariableConcept.otf" --italic-font "fonts/MyriadVariableConcept-Italic.otf"
See --help for the spacing, color, output directory and additional brands.

No font file, font subset, text element or web font is written to the output.
"""
from __future__ import annotations

import argparse
from contextlib import ExitStack
import ctypes as C
from ctypes.util import find_library
from dataclasses import dataclass
from html import escape
from itertools import groupby
import math
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont


BRANDS = (
    "Company", "Community", "com", "Nederland", "Gallery", "Church",
    "Radio", "Casino", "World", "Art", "Network", "Science", "Shop",
    "Link", "_xyz_", "30", "App",
)
PREFIX = "Mimesia"
SEPARATOR = "\u00b7"
WEIGHT = 600
WIDTH = 90
DEFAULT_GAP = 0.15  # em, measured between the visible outlines
DEFAULT_PADDING = 0.02  # em, same on every side
MIMESIA_BLUE = "#2269ca"  # mimesia/blue, scss/blue.scss
README_START = "<!-- wordmarks:start -->"
README_END = "<!-- wordmarks:end -->"

@dataclass(frozen=True)
class Brand:
    text: str
    italic: bool = False


def parse_brand(value: str) -> Brand:
    """A whole suffix enclosed in underscores uses the true italic face."""
    italic = len(value) >= 2 and value.startswith("_") and value.endswith("_")
    text = value[1:-1] if italic else value
    if not text.strip():
        raise ValueError(f"Empty brand suffix: {value!r}.")
    return Brand(text, italic)


Bounds = tuple[float, float, float, float]
Glyph = tuple[int, int, int, int, int]


def number(value: float) -> str:
    """Stable, compact SVG numbers in font units."""
    result = f"{value:.4f}".rstrip("0").rstrip(".")
    return "0" if result in {"", "-0"} else result


def union(bounds: list[Bounds]) -> Bounds:
    return (
        min(b[0] for b in bounds), min(b[1] for b in bounds),
        max(b[2] for b in bounds), max(b[3] for b in bounds),
    )


def native_shape(data: bytes, upem: int, axes: dict[str, float], runs: list[str]):
    """Use a system HarfBuzz library when the Python binding isn't installed."""
    library = find_library("harfbuzz")
    if not library:
        raise RuntimeError("Install HarfBuzz bindings: python -m pip install uharfbuzz")
    lib = C.CDLL(library)

    class Info(C.Structure):
        _fields_ = [(name, C.c_uint32) for name in
                    ("codepoint", "mask", "cluster", "var1", "var2")]

    class Position(C.Structure):
        _fields_ = [(name, C.c_int32) for name in
                    ("x_advance", "y_advance", "x_offset", "y_offset", "var")]

    class Variation(C.Structure):
        _fields_ = [("tag", C.c_uint32), ("value", C.c_float)]

    ptr, uint, integer = C.c_void_p, C.c_uint, C.c_int

    def function(name, result, *args):
        f = getattr(lib, name)
        f.restype, f.argtypes = result, list(args)
        return f

    blob_create = function("hb_blob_create", ptr, C.c_char_p, uint, integer, ptr, ptr)
    blob_destroy = function("hb_blob_destroy", None, ptr)
    face_create = function("hb_face_create", ptr, ptr, uint)
    face_destroy = function("hb_face_destroy", None, ptr)
    font_create = function("hb_font_create", ptr, ptr)
    font_destroy = function("hb_font_destroy", None, ptr)
    font_funcs = function("hb_ot_font_set_funcs", None, ptr)
    font_scale = function("hb_font_set_scale", None, ptr, integer, integer)
    font_variations = function("hb_font_set_variations", None, ptr, C.POINTER(Variation), uint)
    buf_create = function("hb_buffer_create", ptr)
    buf_destroy = function("hb_buffer_destroy", None, ptr)
    buf_add = function("hb_buffer_add_utf8", None, ptr, C.c_char_p, integer, uint, integer)
    buf_guess = function("hb_buffer_guess_segment_properties", None, ptr)
    shape = function("hb_shape", None, ptr, ptr, ptr, uint)
    infos = function("hb_buffer_get_glyph_infos", C.POINTER(Info), ptr, C.POINTER(uint))
    positions = function("hb_buffer_get_glyph_positions", C.POINTER(Position), ptr, C.POINTER(uint))

    blob = blob_create(data, len(data), 0, None, None)
    face = face_create(blob, 0)
    font = font_create(face)
    try:
        font_funcs(font)
        font_scale(font, upem, upem)
        values = (Variation * len(axes))(*[
            Variation(int.from_bytes(tag.encode("ascii"), "big"), v) for tag, v in axes.items()
        ])
        font_variations(font, values, len(values))
        output = {}
        for run in runs:
            buf = buf_create()
            try:
                encoded = run.encode("utf-8")
                buf_add(buf, encoded, len(encoded), 0, len(encoded))
                buf_guess(buf)
                shape(font, buf, None, 0)
                count = uint()
                ii = infos(buf, C.byref(count))
                n = count.value
                pp = positions(buf, C.byref(count))
                output[run] = [
                    (ii[j].codepoint, pp[j].x_advance, pp[j].y_advance,
                     pp[j].x_offset, pp[j].y_offset)
                    for j in range(n)
                ]
            finally:
                buf_destroy(buf)
        return output
    finally:
        font_destroy(font)
        face_destroy(face)
        blob_destroy(blob)


def shape_runs(data: bytes, upem: int, axes: dict[str, float], runs: list[str]):
    """Shape at the same variable-font coordinates as the outlines."""
    try:
        import uharfbuzz as hb
    except ImportError:
        return native_shape(data, upem, axes, runs)
    face = hb.Face(data)
    font = hb.Font(face)
    hb.ot_font_set_funcs(font)
    font.scale = (upem, upem)
    font.set_variations(axes)
    shaped = {}
    for run in runs:
        buffer = hb.Buffer()
        buffer.add_str(run)
        buffer.guess_segment_properties()
        hb.shape(font, buffer)
        shaped[run] = [
            (i.codepoint, p.x_advance, p.y_advance, p.x_offset, p.y_offset)
            for i, p in zip(buffer.glyph_infos, buffer.glyph_positions)
        ]
    return shaped


@dataclass
class Run:
    placements: list[tuple[object, str, float, float]]
    bounds: Bounds


def outline_run(font: TTFont, glyph_set, text: str, shaped: list[Glyph]) -> Run:
    """Collect shaped glyph placements and their true curve bounds."""
    x = y = 0
    placements, boxes = [], []
    for gid, xa, ya, xo, yo in shaped:
        if gid == 0:
            raise ValueError(f"Missing glyph in {text!r}; no silent font substitution.")
        name = font.getGlyphName(gid)
        gx, gy = x + xo, y + yo
        pen = BoundsPen(glyph_set)
        glyph_set[name].draw(TransformPen(pen, (1, 0, 0, 1, gx, gy)))
        if pen.bounds is not None:
            boxes.append(pen.bounds)
            placements.append((glyph_set, name, gx, gy))
        x, y = x + xa, y + ya
    if not boxes:
        raise ValueError(f"No visible outlines for {text!r}.")
    return Run(placements, union(boxes))


def compose(prefix: Run, dot: Run, suffix: Run, gap: float) -> Run:
    """The middle dot and suffix are spaced by edge-to-edge gaps, not spaces."""
    placements, boxes = [], []
    cursor = 0.0
    for run in (prefix, dot, suffix):
        x_shift = cursor - run.bounds[0]
        placements.extend((gs, name, x + x_shift, y) for gs, name, x, y in run.placements)
        l, b, r, t = run.bounds
        boxes.append((l + x_shift, b, r + x_shift, t))
        cursor = r + x_shift + gap
    return Run(placements, union(boxes))


def slug(brand: str) -> str:
    suffix = re.sub(r"[^a-z0-9]+", "-", brand.lower()).strip("-")
    if not suffix:
        raise ValueError(f"Cannot create a filename for {brand!r}.")
    return "mimesia-" + suffix


def svg_markup(run: Run, label: str, fill: str,
               padding: float, top: int, bottom: int) -> str:
    """Flatten the placements into one path, in SVG's downward Y coordinate system."""
    width = math.ceil(run.bounds[2] + padding * 2)
    height = top - bottom
    paths = []
    # Keep one SVG path, but resolve components through their own font's glyph set.
    for _, group in groupby(run.placements, key=lambda placement: id(placement[0])):
        placements = list(group)
        glyph_set = placements[0][0]
        pen = SVGPathPen(glyph_set, ntos=number)
        for _, name, x, y in placements:
            glyph_set[name].draw(TransformPen(pen, (1, 0, 0, -1, x + padding, top - y)))
        paths.append(pen.getCommands())
    # Include no text nodes used for rendering; title/aria-label are accessible metadata.
    label = escape(label, quote=True)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'role="img" aria-label="{label}">\n'
        f'  <title>{label}</title>\n'
        f'  <path fill="{escape(fill, quote=True)}" d="{"".join(paths)}"/>\n'
        '</svg>\n'
    )


def preview_html(items: list[tuple[str, str]]) -> str:
    def image(filename: str, label: str) -> str:
        src = escape(filename, quote=True)
        return f'<a href="{src}"><img src="{src}" alt="{escape(label, quote=True)}"></a>'

    rows = "\n".join(
        f'      <tr><td>{image(filename, label)}</td>'
        f'<td class="blue">{image(filename, label)}</td></tr>'
        for filename, label in items
    )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Mimesia wordmarks</title>
<style>
:root {{ color-scheme: light; }}
body {{ margin: 0; padding: 2rem; background: white; color: black; font: 1rem/1.5 system-ui, sans-serif; }}
h1 {{ font-size: 1.25rem; font-weight: 500; margin: 0 0 1.5rem; }}
.proof {{ overflow-x: auto; }}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{ width: 50%; text-align: left; padding: .875rem 1rem; vertical-align: middle; }}
th {{ font-weight: 500; }}
td img {{ display: block; height: 2.5rem; width: auto; max-width: none; filter: brightness(0); }}
.blue {{ background: {MIMESIA_BLUE}; color: white; }}
.blue img {{ filter: brightness(0) invert(1); }}
a {{ display: inline-block; color: inherit; }}
a:focus-visible {{ outline: 2px solid currentColor; outline-offset: 4px; }}
</style>
</head>
<body>
<h1>Mimesia wordmarks</h1>
<div class="proof">
  <table aria-label="Wordmark color comparison">
    <thead><tr><th scope="col">Black on white</th><th scope="col" class="blue">White on Mimesia Blue</th></tr></thead>
    <tbody>
{rows}
    </tbody>
  </table>
</div>
</body>
</html>
"""



def readme_gallery(items: list[tuple[str, str]]) -> str:
    """Embed the existing SVGs directly, at one consistent display height."""
    lines = ["| Wordmark | SVG |", "| --- | --- |"]
    for filename, label in items:
        src = f"svg/{filename}"
        alt = escape(label, quote=True).replace("|", "&#124;")
        lines.append(f'| <img src="{src}" alt="{alt}" height="32"> | [`{filename}`]({src}) |')
    return "\n".join(lines)


def refresh_readme_gallery(out: Path, readme: Path) -> bool:
    """Refresh only the marked gallery, including extra SVGs in the directory."""
    if not readme.is_file():
        return False
    original = readme.read_text(encoding="utf-8")
    if original.count(README_START) != 1 or original.count(README_END) != 1:
        return False
    before, remainder = original.split(README_START, 1)
    if README_END not in remainder:
        return False
    _, after = remainder.split(README_END, 1)
    files = {path.name: path for path in out.glob("mimesia-*.svg")
             if re.fullmatch(r"mimesia-[a-z0-9-]+\.svg", path.name) and path.is_file()}
    order = [slug(parse_brand(b).text) + ".svg" for b in BRANDS]
    names = [name for name in order if name in files]
    names.extend(sorted(files.keys() - set(names)))
    items = []
    for name in names:
        root = ET.parse(files[name]).getroot()
        label = root.get("aria-label") or root.findtext("{http://www.w3.org/2000/svg}title") or name
        items.append((name, label))
    updated = before + README_START + "\n\n" + readme_gallery(items) + "\n\n" + README_END + after
    if updated != original:
        readme.write_text(updated, encoding="utf-8", newline="\n")
        return True
    return False


def refresh_project_gallery(out: Path) -> None:
    # Keep test/custom output entirely self-contained. Only the repository's
    # own svg/ directory may refresh its README; preserve the rest of the file.
    project = Path(__file__).resolve().parent
    if out.resolve() == project / "svg" and refresh_readme_gallery(out, project / "README.md"):
        print("Updated the README wordmark gallery.")


def design_axes(wght: float = WEIGHT, wdth: float = WIDTH) -> dict[str, float]:
    values = {"wght": wght, "wdth": wdth}
    for tag, value in values.items():
        if not math.isfinite(value) or value <= 0:
            raise ValueError(f"{tag} must be finite and positive.")
    return values


def requested_coordinates(wght: float, wdth: float) -> str:
    return f"wght={number(wght)} and wdth={number(wdth)}"


def add_axis_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--wght", "--weight", type=finite_nonnegative, default=WEIGHT,
                        help=f"Variable weight coordinate (default: {WEIGHT})")
    parser.add_argument("--wdth", "--width", type=finite_nonnegative, default=WIDTH,
                        help=f"Variable width coordinate (default: {WIDTH})")


def font_location(font: TTFont, italic: bool, allow_other_font: bool, requested: dict[str, float]):
    family = font["name"].getBestFamilyName() or ""
    if "myriad" not in family.casefold() and not allow_other_font:
        raise ValueError(f"Expected Myriad Variable, found {family!r}.")
    if "fvar" not in font:
        raise ValueError("This font is not variable; variable weight and width axes are required.")
    actual_italic = bool(font["OS/2"].fsSelection & 1 or font["head"].macStyle & 2)
    if actual_italic != italic:
        raise ValueError(f"Expected a genuine {'italic' if italic else 'upright'} face, found {family!r}.")
    axes = {axis.axisTag: axis for axis in font["fvar"].axes}
    for tag, value in requested.items():
        axis = axes.get(tag)
        if axis is None or not axis.minValue <= value <= axis.maxValue:
            raise ValueError(f"The variable {tag} axis must support {tag}={number(value)}.")
    location = {tag: axis.defaultValue for tag, axis in axes.items()}
    location.update(requested)
    return family, location


def generate(font_path: Path, out: Path, brands: list[str], gap: float,
             padding: float, fill: str, allow_other_font: bool, preview: bool,
             italic_font_path: Path | None = None, *, wght: float = WEIGHT,
             wdth: float = WIDTH) -> int:
    requested = design_axes(wght, wdth)
    parsed = [parse_brand(brand) for brand in brands]
    names = [slug(brand.text) for brand in parsed]
    if len(set(names)) != len(names):
        raise ValueError("Duplicate output filenames; check the brand names.")
    if any(brand.italic for brand in parsed) and italic_font_path is None:
        raise ValueError("Italic brand suffixes require --italic-font with the licensed Myriad Variable Italic file.")
    with ExitStack() as stack:
        faces = {}
        for italic, path in ((False, font_path), (True, italic_font_path)):
            if italic and not any(brand.italic for brand in parsed):
                continue
            if path.suffix.lower() not in {".otf", ".ttf"}:
                raise ValueError("Provide local OpenType .otf or .ttf variable fonts.")
            font = stack.enter_context(TTFont(path))
            family, location = font_location(font, italic, allow_other_font, requested)
            upem = font["head"].unitsPerEm
            if italic and upem != faces[False][2]:
                raise ValueError("The roman and italic fonts must have matching units per em.")
            glyph_set = font.getGlyphSet(location=location)
            strings = [brand.text for brand in parsed if brand.italic == italic]
            if not italic:
                strings = [PREFIX, SEPARATOR, *strings]
            strings = list(dict.fromkeys(strings))
            shaped = shape_runs(path.read_bytes(), upem, location, strings)
            runs = {text: outline_run(font, glyph_set, text, shaped[text]) for text in strings}
            faces[italic] = (family, location, upem, runs)
        family, location, upem, roman = faces[False]
        marks = [compose(roman[PREFIX], roman[SEPARATOR], faces[b.italic][3][b.text], gap * upem) for b in parsed]

        # A common vertical box, based on the entire batch, preserves the baseline,
        # cap height and descenders at any displayed SVG height.
        pad = padding * upem
        _, min_y, _, max_y = union([mark.bounds for mark in marks])
        top, bottom = math.ceil(max_y + pad), math.floor(min_y - pad)

        # Build everything before writing, so missing glyphs don't create a partial batch.
        assets, items = {}, []
        for name, brand, mark in zip(names, parsed, marks):
            filename = name + ".svg"
            label = f"{PREFIX} {SEPARATOR} {brand.text}"
            assets[filename] = svg_markup(mark, label, fill, pad, top, bottom)
            items.append((filename, label))
        if preview:
            assets["preview.html"] = preview_html(items)

    out.mkdir(parents=True, exist_ok=True)
    for filename, markup in assets.items():
        (out / filename).write_text(markup, encoding="utf-8", newline="\n")
    refresh_project_gallery(out)
    print(f"{family}: " + ", ".join(f"{tag}={number(value)}" for tag, value in location.items()))
    print(f"Generated {len(brands)} SVG wordmarks in {out.resolve()}")
    if preview:
        print(f"Open {(out / 'preview.html').resolve()} to review the set.")
    return len(brands)


def finite_nonnegative(value: str) -> float:
    v = float(value)
    if not math.isfinite(v) or v < 0:
        raise argparse.ArgumentTypeError("must be a finite, non-negative number")
    return v


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("font", type=Path, help="Local licensed Myriad Variable .otf or .ttf")
    parser.add_argument("--italic-font", type=Path, help="Local licensed Myriad Variable Italic .otf or .ttf")
    parser.add_argument("--out", type=Path, default=Path("svg"), help="Output directory (default: svg)")
    add_axis_arguments(parser)
    parser.add_argument("--gap", type=finite_nonnegative, default=DEFAULT_GAP,
                        help=f"Visible gap on either side of the dot, in em (default: {DEFAULT_GAP})")
    parser.add_argument("--padding", type=finite_nonnegative, default=DEFAULT_PADDING,
                        help="Uniform outer padding in em (default: 0.02)")
    parser.add_argument("--fill", default="currentColor",
                        help="SVG fill; currentColor (default), black, white or hex e.g. '#0044cc'")
    parser.add_argument("--brand", action="append", default=[], metavar="SUFFIX",
                        help="Append a brand suffix; enclose the entire suffix in underscores for italics")
    parser.add_argument("--no-preview", action="store_true", help="Write only SVG files")
    parser.add_argument("--allow-other-font", action="store_true",
                        help="Testing only: permit a non-Myriad variable font")
    args = parser.parse_args()
    if not re.fullmatch(r"currentColor|black|white|#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?", args.fill):
        parser.error("--fill must be currentColor, black, white, #RGB or #RRGGBB")
    try:
        generate(args.font, args.out, [*BRANDS, *args.brand], args.gap,
                 args.padding, args.fill, args.allow_other_font, not args.no_preview, args.italic_font,
                 wght=args.wght, wdth=args.wdth)
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"Error: {error}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
