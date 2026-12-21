import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import unittest
import xml.etree.ElementTree as ET

from fontTools import varLib
from fontTools.designspaceLib import AxisDescriptor, DesignSpaceDocument, SourceDescriptor
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

import generate as gm


def make_master(path: Path, weight: int, is_ttf: bool, width_axis: int, italic: bool) -> None:
    """Create a simple geometric font fixture, never a substitute wordmark font."""
    chars = set("".join(gm.BRANDS) + gm.PREFIX + gm.SEPARATOR)
    cmap = {ord(c): f"g{ord(c):04X}" for c in sorted(chars)}
    order = [".notdef", *cmap.values()]
    builder = FontBuilder(1000, isTTF=is_ttf)
    builder.setupGlyphOrder(order)
    builder.setupCharacterMap(cmap)
    outlines, metrics = {}, {}
    for c, name in [(chr(code), n) for code, n in cmap.items()] + [("?", ".notdef")]:
        x = 30
        y = -170 if c in "gjpy_" else (240 if c == gm.SEPARATOR else 0)
        width = (100 + (weight - 400) // 8) if c == gm.SEPARATOR else (240 + (weight - 400) // 4)
        width += (width_axis - 90) * 2
        top = y + 100 if c in "_" + gm.SEPARATOR else (700 if c.isupper() else 490)
        pen = TTGlyphPen(None) if is_ttf else T2CharStringPen(0, None)
        pen.moveTo((x, y))
        pen.lineTo((x + width, y))
        pen.lineTo((x + width + (90 if italic else 0), top))
        pen.lineTo((x + (90 if italic else 0), top))
        pen.closePath()
        outlines[name] = pen.glyph() if is_ttf else pen.getCharString()
        metrics[name] = (width + 70, x)
    style = ("Regular" if weight == 400 else "Bold") if not italic else ("Italic" if weight == 400 else "Bold Italic")
    unique = f"FixtureSans-{weight}-{width_axis}-{style.replace(' ', '')}"
    if is_ttf:
        builder.setupGlyf(outlines)
    else:
        builder.setupCFF(
            unique,
            {"FullName": f"Fixture Sans {style}", "FamilyName": "Fixture Sans",
             "Weight": "Regular", "ItalicAngle": -12 if italic else 0}, outlines, {},
        )
    builder.setupHorizontalMetrics(metrics)
    builder.setupHorizontalHeader(ascent=800, descent=-200)
    builder.setupNameTable({
        "familyName": "Fixture Sans", "styleName": style,
        "uniqueFontIdentifier": unique, "fullName": f"Fixture Sans {style}",
        "psName": unique,
    })
    builder.setupOS2(sTypoAscender=800, sTypoDescender=-200, usWinAscent=800,
                     usWinDescent=200, usWeightClass=weight, fsSelection=1 if italic else 0)
    builder.font["head"].macStyle = 2 if italic else 0
    builder.setupPost(italicAngle=-12 if italic else 0)
    addOpenTypeFeaturesFromString(
        builder.font, f'feature kern {{ pos {cmap[ord("M")]} {cmap[ord("i")]} -40; }} kern;',
    )
    builder.save(path)


def make_font(root: Path, is_ttf: bool, italic: bool = False) -> Path:
    suffix = "ttf" if is_ttf else "otf"
    ds = DesignSpaceDocument()
    axis = AxisDescriptor()
    axis.name, axis.tag = "Weight", "wght"
    axis.minimum, axis.default, axis.maximum = 400, 400, 800
    ds.addAxis(axis)
    axis = AxisDescriptor()
    axis.name, axis.tag = "Width", "wdth"
    axis.minimum, axis.default, axis.maximum = 80, 100, 100
    ds.addAxis(axis)
    for weight in (400, 800):
        for width in (80, 100):
            path = root / f"{weight}-{width}-{italic}.{suffix}"
            make_master(path, weight, is_ttf, width, italic)
            source = SourceDescriptor()
            source.path, source.name = str(path), f"{weight}-{width}"
            source.location = {"Weight": weight, "Width": width}
            ds.addSource(source)
    font, _, _ = varLib.build(ds)
    path = root / f"fixture-{italic}.{suffix}"
    font.save(path)
    font.close()
    return path


class GeneratorTests(unittest.TestCase):
    def check_fixture(self, is_ttf: bool) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            path = make_font(root, is_ttf)
            italic_path = make_font(root, is_ttf, italic=True)
            out = root / "svg"
            args = (path, out, list(gm.BRANDS), gm.DEFAULT_GAP,
                    gm.DEFAULT_PADDING, "currentColor", True, True, italic_path)
            self.assertEqual(gm.generate(*args), 17)
            files = sorted(out.glob("*.svg"))
            self.assertEqual(len(files), 17)
            ns = {"s": "http://www.w3.org/2000/svg"}
            heights, widths = set(), set()
            for f in files:
                node = ET.parse(f).getroot()
                x, y, w, h = map(int, node.attrib["viewBox"].split())
                self.assertEqual((x, y), (0, 0))
                self.assertGreater(w, 0)
                heights.add(h)
                widths.add(w)
                self.assertEqual([c.tag.split("}")[-1] for c in node], ["title", "path"])
                self.assertGreater(len(node.find("s:path", ns).attrib["d"]), 100)
                self.assertEqual(node.find("s:path", ns).attrib["fill"], "currentColor")
                self.assertEqual(node.attrib["aria-label"], node.find("s:title", ns).text)
            self.assertEqual(len(heights), 1)
            self.assertGreater(len(widths), 1)
            for name, label in [("xyz", "xyz"), ("com", "com")]:
                node = ET.parse(out / f"mimesia-{name}.svg").getroot()
                self.assertEqual(node.find("s:title", ns).text, f"Mimesia · {label}")
            proof = (out / "preview.html").read_text(encoding="utf-8")
            self.assertEqual(proof.count("<img "), 34)
            self.assertIn("background: #2269ca", proof)
            self.assertIn("filter: brightness(0) invert(1)", proof)
            for f in files:
                self.assertEqual(proof.count(f'src="{f.name}"'), 2)
            self.assertEqual(len(list(out.iterdir())), 18)

            # Italic suffix must use the true italic glyphs rather than a roman suffix
            # or literal underscores. A second generation with plain xyz must differ.
            gm.generate(path, root / "roman", ["xyz", "Company"], gm.DEFAULT_GAP,
                        gm.DEFAULT_PADDING, "currentColor", True, False)
            italic = ET.parse(out / "mimesia-xyz.svg").getroot()[1].attrib["d"]
            roman = ET.parse(root / "roman" / "mimesia-xyz.svg").getroot()[1].attrib["d"]
            self.assertNotEqual(italic, roman)
            with self.assertRaisesRegex(ValueError, "require --italic-font"):
                gm.generate(path, root / "missing", ["_xyz_"], 0.125, 0.02, "currentColor", True, False)
            with self.assertRaisesRegex(ValueError, "genuine italic"):
                gm.generate(path, root / "fake", ["_xyz_"], 0.125, 0.02, "currentColor", True, False, path)
            before = {f.name: hashlib.sha256(f.read_bytes()).digest() for f in out.iterdir()}
            gm.generate(*args)
            self.assertEqual(before, {f.name: hashlib.sha256(f.read_bytes()).digest() for f in out.iterdir()})

            with TTFont(path) as tt:
                location = gm.design_axes()
                self.assertEqual(location, {"wght": 600, "wdth": 90})
                shaped = gm.shape_runs(path.read_bytes(), 1000, location, ["Mi", "M", "i"])
                self.assertEqual(
                    sum(g[1] for g in shaped["Mi"]),
                    sum(g[1] for s in ["M", "i"] for g in shaped[s]) - 40,
                )
                glyphs = tt.getGlyphSet(location=location)
                run = gm.outline_run(tt, glyphs, "M", shaped["M"])
                self.assertEqual(run.bounds[2] - run.bounds[0], 290)
                texts = ["Mimesia", gm.SEPARATOR, "Company"]
                shaped = gm.shape_runs(path.read_bytes(), 1000, location, texts)
                runs = [gm.outline_run(tt, glyphs, s, shaped[s]) for s in texts]
                mark = gm.compose(*runs, gm.DEFAULT_GAP * 1000)
                self.assertEqual(mark.bounds[2], sum(r.bounds[2] - r.bounds[0] for r in runs) + 300)
                _, custom = gm.font_location(tt, False, True, gm.design_axes(500, 85))
                self.assertEqual(custom, {"wght": 500, "wdth": 85})
                shaped = gm.shape_runs(path.read_bytes(), 1000, custom, ["M"])
                run = gm.outline_run(tt, tt.getGlyphSet(location=custom), "M", shaped["M"])
                self.assertEqual(run.bounds[2] - run.bounds[0], 255)

            custom_args = (path, root / "custom", list(gm.BRANDS), gm.DEFAULT_GAP,
                           gm.DEFAULT_PADDING, "currentColor", True, False, italic_path)
            gm.generate(*custom_args, wght=500, wdth=85)
            for name in ("mimesia-company.svg", "mimesia-xyz.svg"):
                self.assertNotEqual((out / name).read_bytes(), (root / "custom" / name).read_bytes())
            with self.assertRaisesRegex(ValueError, "wdth=70"):
                gm.generate(*custom_args, wdth=70)
            with self.assertRaisesRegex(ValueError, "wght=1000"):
                gm.generate(*custom_args, wght=1000)

            with self.assertRaisesRegex(ValueError, "Expected Myriad Variable"):
                gm.generate(path, root / "reject", list(gm.BRANDS), 0.125, 0.02,
                            "currentColor", False, False, italic_path)

    def test_readme_gallery(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            svg = root / "svg"
            svg.mkdir()
            readme = root / "README.md"
            readme.write_text("# Before\n\n" + gm.README_START + "\nOld\n" +
                              gm.README_END + "\n\n# After\n", encoding="utf-8")
            for name, label in (("xyz", "Mimesia · xyz"), ("company", "Mimesia · Company"),
                                ("studio", "Mimesia · Studio")):
                (svg / f"mimesia-{name}.svg").write_text(
                    f'<svg xmlns="http://www.w3.org/2000/svg" aria-label="{label}"/>',
                    encoding="utf-8")
            self.assertTrue(gm.refresh_readme_gallery(svg, readme))
            updated = readme.read_text(encoding="utf-8")
            self.assertTrue(updated.startswith("# Before\n"))
            self.assertTrue(updated.endswith("# After\n"))
            self.assertEqual(updated.count("<img "), 3)
            self.assertLess(updated.index("mimesia-company.svg"), updated.index("mimesia-xyz.svg"))
            self.assertLess(updated.index("mimesia-xyz.svg"), updated.index("mimesia-studio.svg"))
            self.assertIn('alt="Mimesia · xyz" height="32"', updated)
            self.assertFalse(gm.refresh_readme_gallery(svg, readme))
            (svg / "mimesia-studio.svg").unlink()
            self.assertTrue(gm.refresh_readme_gallery(svg, readme))
            self.assertNotIn("mimesia-studio.svg", readme.read_text(encoding="utf-8"))

    def test_axis_arguments(self):
        parser = argparse.ArgumentParser()
        gm.add_axis_arguments(parser)
        default = parser.parse_args([])
        self.assertEqual((default.wght, default.wdth), (600, 90))
        chosen = parser.parse_args(["--wght", "525.5", "--wdth", "85"])
        self.assertEqual((chosen.wght, chosen.wdth), (525.5, 85))
        aliases = parser.parse_args(["--weight", "500", "--width", "80"])
        self.assertEqual((aliases.wght, aliases.wdth), (500, 80))
        self.assertEqual(gm.DEFAULT_GAP, .15)
        for invalid in (float("nan"), float("inf"), 0, -1):
            with self.assertRaises(ValueError):
                gm.design_axes(invalid, 90)

    def test_brand_syntax(self):
        self.assertEqual(gm.parse_brand("_xyz_"), gm.Brand("xyz", True))
        self.assertEqual(gm.parse_brand("x_y_z"), gm.Brand("x_y_z"))
        self.assertEqual(gm.parse_brand("Gallery"), gm.Brand("Gallery"))
        with self.assertRaises(ValueError):
            gm.parse_brand("__")

    def test_truetype(self):
        self.check_fixture(True)

    def test_cff2(self):
        self.check_fixture(False)


if __name__ == "__main__":
    unittest.main()
