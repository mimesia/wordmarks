#!/usr/bin/env python3
"""Generate path-only Mimesia wordmarks using a locally installed variable font.

Install: python -m pip install -r requirements-installed.txt
Run:     python generate_installed.py
         python generate_installed.py --list-fonts

This uses the desktop font system (including fonts activated in Adobe Creative
Cloud and available to third-party desktop applications). It does not retrieve,
copy, embed, or reconstruct font files.
"""
from __future__ import annotations

import argparse
from html import escape
import math
import os
from pathlib import Path
import re
import sys

# Keep DirectWrite (the default Qt Windows backend) in use on Windows.
# Only select the offscreen platform for a headless Linux machine.
if sys.platform.startswith("linux") and not (
    os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")
):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import (
        QFont, QFontDatabase, QFontInfo, QGuiApplication, QPainterPath,
        QTextLayout, QTextOption,
    )
except ImportError as error:
    raise SystemExit(
        "Install the installed-font generator dependencies: "
        "python -m pip install -r requirements-installed.txt"
    ) from error

from generate import (
    BRANDS, DEFAULT_GAP, DEFAULT_PADDING, PREFIX, SEPARATOR, WEIGHT,
    finite_nonnegative, number, preview_html, slug,
)

# Integer design resolution, independent of screen DPI. All inputs are in em.
EM = 1000


def font_candidates() -> list[str]:
    """List installed Myriad families, not filesystem paths or font data."""
    return sorted(
        {name for name in QFontDatabase.families() if "myriad" in name.casefold()},
        key=str.casefold,
    )


def axis_name(axis) -> str:
    return bytes(axis.tag().toString()).decode("ascii")


def base_font(family: str) -> QFont:
    font = QFont(family)
    font.setPixelSize(EM)
    font.setStyle(QFont.Style.StyleNormal)
    font.setWeight(QFont.Weight.Normal)
    font.setKerning(True)
    font.setStyleStrategy(
        QFont.StyleStrategy.PreferOutline | QFont.StyleStrategy.NoFontMerging
    )
    font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    return font


def available_axes(font: QFont):
    info = QFontInfo(font)
    return info, {axis_name(a): a for a in info.variableAxes()}


def installed_font(family: str | None = None, allow_other_font: bool = False):
    """Select an actual upright variable family and pin every axis."""
    families = {name.casefold(): name for name in QFontDatabase.families()}
    if family:
        if family.casefold() not in families:
            raise ValueError(f"{family!r} is not available in the desktop font system.")
        candidates = [families[family.casefold()]]
    else:
        candidates = font_candidates()
    if not candidates:
        raise ValueError(
            "No Myriad fonts found. Add Myriad Variable on Adobe Fonts, then "
            "Install family in Creative Cloud > Fonts > Added fonts. Restart this script."
        )
    choices = []
    for name in candidates:
        if "myriad" not in name.casefold() and not allow_other_font:
            raise ValueError(f"Expected a Myriad family, not {name!r}.")
        candidate = base_font(name)
        info, axes = available_axes(candidate)
        # QFont is only a request. Reject a substituted font and static instances.
        if info.family().casefold() != name.casefold() or info.italic():
            continue
        weight_axis = axes.get("wght")
        if weight_axis and weight_axis.minimumValue() <= WEIGHT <= weight_axis.maximumValue():
            choices.append((candidate, info.family(), axes))
    if not choices:
        raise ValueError(
            "No upright Myriad variable face with a wght axis supporting 500 was found. "
            "Use --list-fonts to inspect installed families and axes."
        )
    if len(choices) > 1:
        preferred = [
            choice for name in ("myriad vf", "myriad variable", "myriad variable concept")
            for choice in choices if choice[1].casefold() == name
        ]
        if len(preferred) == 1:
            choices = preferred
        else:
            raise ValueError(
                "Multiple suitable variable families: "
                + ", ".join(choice[1] for choice in choices)
                + ". Select one explicitly with --family."
            )
    font, resolved, axes = choices[0]
    for name, axis in axes.items():
        font.setVariableAxis(axis.tag(), WEIGHT if name == "wght" else axis.defaultValue())
    actual, _ = available_axes(font)
    if actual.family().casefold() != resolved.casefold() or actual.italic():
        raise ValueError("The requested axes resolved to a different or italic font.")
    return font, resolved, axes


def shape_run(font: QFont, family: str, text: str) -> QPainterPath:
    """Shape a run through Qt; draw only glyphs from the requested face."""
    options = QTextOption()
    options.setTextDirection(Qt.LayoutDirection.LeftToRight)
    options.setWrapMode(QTextOption.WrapMode.NoWrap)
    layout = QTextLayout(text, font)
    layout.setTextOption(options)
    layout.beginLayout()
    line = layout.createLine()
    if not line.isValid():
        layout.endLayout()
        raise ValueError(f"Cannot shape {text!r}.")
    line.setLineWidth(1_000_000)
    line.setPosition(QPointF(0, 0))
    layout.endLayout()
    baseline = line.ascent()
    result = QPainterPath()
    result.setFillRule(Qt.FillRule.WindingFill)
    for run in layout.glyphRuns():
        raw = run.rawFont()
        if not raw.isValid() or raw.familyName().casefold() != family.casefold():
            raise ValueError(f"Font substitution while shaping {text!r}: {raw.familyName()!r}.")
        glyphs, positions = run.glyphIndexes(), run.positions()
        if not glyphs or len(glyphs) != len(positions) or 0 in glyphs:
            raise ValueError(f"Missing glyphs while shaping {text!r}; no silent fallback.")
        for glyph, position in zip(glyphs, positions):
            path = raw.pathForGlyph(glyph)
            path.translate(position.x(), position.y() - baseline)
            result.addPath(path)
    if result.isEmpty() or result.boundingRect().isEmpty():
        raise ValueError(f"No visible outlines for {text!r}.")
    return result


def outline_data(path: QPainterPath) -> str:
    """Serialize Qt's closed glyph contours as absolute SVG path commands."""
    commands, contour = [], []
    i = 0

    def point(e):
        return f"{number(e.x)} {number(e.y)}"

    def finish():
        if len(contour) > 1:
            commands.extend([*contour, "Z"])
        contour.clear()

    while i < path.elementCount():
        element = path.elementAt(i)
        if element.isMoveTo():
            finish()
            contour.append(f"M{point(element)}")
        elif element.isLineTo():
            contour.append(f"L{point(element)}")
        elif element.isCurveTo():
            if i + 2 >= path.elementCount():
                raise ValueError("Incomplete cubic outline.")
            second, end = path.elementAt(i + 1), path.elementAt(i + 2)
            if (
                second.type != QPainterPath.ElementType.CurveToDataElement
                or end.type != QPainterPath.ElementType.CurveToDataElement
            ):
                raise ValueError("Unexpected cubic outline format.")
            contour.append(f"C{point(element)} {point(second)} {point(end)}")
            i += 2
        else:
            raise ValueError("Unsupported outline element.")
        i += 1
    finish()
    if not commands:
        raise ValueError("Empty serialized outline.")
    return " ".join(commands)


def check_weight(font: QFont, family: str, axes) -> None:
    """Fail if the desktop renderer ignores the requested variable weight."""
    axis = axes["wght"]
    sample = PREFIX
    expected = outline_data(shape_run(font, family, sample))
    variants = []
    for endpoint in (axis.minimumValue(), axis.maximumValue()):
        variant = QFont(font)
        variant.setVariableAxis(axis.tag(), endpoint)
        data = outline_data(shape_run(variant, family, sample))
        variants.append(data)
        if endpoint != WEIGHT and data == expected:
            raise ValueError(
                "The installed font renderer did not apply wght=500 distinctly "
                "from a different axis coordinate. Do not publish these outlines."
            )
    if variants[0] == variants[1]:
        raise ValueError("The installed font renderer appears to ignore the weight axis.")


def compose(prefix: QPainterPath, dot: QPainterPath, suffix: QPainterPath,
            gap: float) -> QPainterPath:
    mark = QPainterPath()
    mark.setFillRule(Qt.FillRule.WindingFill)
    cursor = 0.0
    for run in (prefix, dot, suffix):
        bounds = run.boundingRect()
        positioned = QPainterPath(run)
        positioned.translate(cursor - bounds.left(), 0)
        mark.addPath(positioned)
        cursor += bounds.width() + gap
    return mark


def generate_installed(
    out: Path, brands: list[str], gap: float, padding: float, fill: str,
    family: str | None = None, preview: bool = True, allow_other_font: bool = False,
) -> int:
    font, resolved, axes = installed_font(family, allow_other_font)
    check_weight(font, resolved, axes)
    names = [slug(brand) for brand in brands]
    if len(set(names)) != len(names):
        raise ValueError("Duplicate output filenames; check the brand names.")
    strings = dict.fromkeys([PREFIX, SEPARATOR, *brands])
    runs = {text: shape_run(font, resolved, text) for text in strings}
    marks = [compose(runs[PREFIX], runs[SEPARATOR], runs[b], gap * EM) for b in brands]
    pad = padding * EM
    # Qt uses downward-positive Y; all runs share baseline Y=0.
    top = math.floor(min(mark.boundingRect().top() for mark in marks) - pad)
    bottom = math.ceil(max(mark.boundingRect().bottom() for mark in marks) + pad)
    height = bottom - top
    assets, items = {}, []
    for name, brand, mark in zip(names, brands, marks):
        label = f"{PREFIX} {SEPARATOR} {brand}"
        filename = name + ".svg"
        width = math.ceil(mark.boundingRect().width() + 2 * pad)
        outline = QPainterPath(mark)
        outline.translate(pad - mark.boundingRect().left(), -top)
        encoded_label = escape(label, quote=True)
        assets[filename] = (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
            f'role="img" aria-label="{encoded_label}">\n'
            f'  <title>{encoded_label}</title>\n'
            f'  <path fill="{escape(fill, quote=True)}" d="{outline_data(outline)}"/>\n'
            '</svg>\n'
        )
        items.append((filename, label))
    if preview:
        assets["preview.html"] = preview_html(items)
    # No output until all font/shaping checks have passed.
    out.mkdir(parents=True, exist_ok=True)
    for filename, markup in assets.items():
        (out / filename).write_text(markup, encoding="utf-8", newline="\n")
    coordinates = ", ".join(
        f"{name}={number(WEIGHT if name == 'wght' else axis.defaultValue())}"
        for name, axis in axes.items()
    )
    print(f"{resolved}: {coordinates}")
    print(f"Generated {len(brands)} SVG wordmarks in {out.resolve()}")
    if preview:
        print(f"Open {(out / 'preview.html').resolve()} to review the set.")
    return len(brands)


def list_fonts() -> None:
    candidates = font_candidates()
    if not candidates:
        print("No Myriad fonts found. Install the family in Creative Cloud's Added fonts.")
        return
    for family in candidates:
        info, axes = available_axes(base_font(family))
        coordinates = ", ".join(
            f"{name}: {number(axis.minimumValue())}–{number(axis.maximumValue())} "
            f"(default {number(axis.defaultValue())})" for name, axis in axes.items()
        )
        print(f"{family}: {coordinates or 'no variable axes exposed'}")
        if info.family() != family:
            print(f"  Resolved family: {info.family()}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--list-fonts", action="store_true", help="List installed Myriad families and axes")
    parser.add_argument("--family", help="Exact locally installed Myriad family name")
    parser.add_argument("--out", type=Path, default=Path("svg"), help="Output directory (default: svg)")
    parser.add_argument("--gap", type=finite_nonnegative, default=DEFAULT_GAP,
                        help="Visible gap on either side of the dot in em")
    parser.add_argument("--padding", type=finite_nonnegative, default=DEFAULT_PADDING,
                        help="Uniform outer padding in em")
    parser.add_argument("--fill", default="currentColor",
                        help="SVG fill; currentColor (default), black, white or #RRGGBB")
    parser.add_argument("--brand", action="append", default=[], metavar="SUFFIX",
                        help="Append an additional brand suffix; repeat as needed")
    parser.add_argument("--no-preview", action="store_true", help="Write only SVG files")
    args = parser.parse_args()
    if not re.fullmatch(r"currentColor|black|white|#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?", args.fill):
        parser.error("--fill must be currentColor, black, white, #RGB or #RRGGBB")
    app = QGuiApplication.instance() or QGuiApplication(["mimesia-wordmarks"])
    try:
        if args.list_fonts:
            list_fonts()
        else:
            generate_installed(
                args.out, [*BRANDS, *args.brand], args.gap, args.padding, args.fill,
                args.family, not args.no_preview,
            )
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"Error: {error}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
