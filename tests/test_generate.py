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


def make_master(path: Path, weight: int, is_ttf: bool) -> None:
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
        top = y + 100 if c in "_" + gm.SEPARATOR else (700 if c.isupper() else 490)
        pen = TTGlyphPen(None) if is_ttf else T2CharStringPen(0, None)
        pen.moveTo((x, y))
        pen.lineTo((x + width, y))
        pen.lineTo((x + width, top))
        pen.lineTo((x, top))
        pen.closePath()
        outlines[name] = pen.glyph() if is_ttf else pen.getCharString()
        metrics[name] = (width + 70, x)
    if is_ttf:
        builder.setupGlyf(outlines)
    else:
        builder.setupCFF(
            f"FixtureSans-{weight}",
            {"FullName": f"Fixture Sans {weight}", "FamilyName": "Fixture Sans",
             "Weight": "Regular"}, outlines, {},
        )
    builder.setupHorizontalMetrics(metrics)
    builder.setupHorizontalHeader(ascent=800, descent=-200)
    builder.setupNameTable({
        "familyName": "Fixture Sans", "styleName": "Regular" if weight == 400 else "Bold",
        "uniqueFontIdentifier": f"Fixture Sans {weight}", "fullName": f"Fixture Sans {weight}",
        "psName": f"FixtureSans-{weight}",
    })
    builder.setupOS2(sTypoAscender=800, sTypoDescender=-200, usWinAscent=800,
                     usWinDescent=200, usWeightClass=weight)
    builder.setupPost()
    addOpenTypeFeaturesFromString(
        builder.font, f'feature kern {{ pos {cmap[ord("M")]} {cmap[ord("i")]} -40; }} kern;',
    )
    builder.save(path)


def make_font(root: Path, is_ttf: bool) -> Path:
    suffix = "ttf" if is_ttf else "otf"
    ds = DesignSpaceDocument()
    axis = AxisDescriptor()
    axis.name, axis.tag = "Weight", "wght"
    axis.minimum, axis.default, axis.maximum = 400, 400, 800
    ds.addAxis(axis)
    for weight in (400, 800):
        path = root / f"{weight}.{suffix}"
        make_master(path, weight, is_ttf)
        source = SourceDescriptor()
        source.path, source.name = str(path), str(weight)
        source.location = {"Weight": weight}
        ds.addSource(source)
    font, _, _ = varLib.build(ds)
    path = root / f"fixture.{suffix}"
    font.save(path)
    font.close()
    return path


class GeneratorTests(unittest.TestCase):
    def check_fixture(self, is_ttf: bool) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            path = make_font(root, is_ttf)
            out = root / "svg"
            args = (path, out, list(gm.BRANDS), gm.DEFAULT_GAP,
                    gm.DEFAULT_PADDING, "currentColor", True, True)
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
            for name, label in [("xyz", "_xyz_"), ("com", "com")]:
                node = ET.parse(out / f"mimesia-{name}.svg").getroot()
                self.assertEqual(node.find("s:title", ns).text, f"Mimesia · {label}")
            self.assertEqual((out / "preview.html").read_text(encoding="utf-8").count("<img "), 17)
            self.assertEqual(len(list(out.iterdir())), 18)

            before = {f.name: hashlib.sha256(f.read_bytes()).digest() for f in out.iterdir()}
            gm.generate(*args)
            self.assertEqual(before, {f.name: hashlib.sha256(f.read_bytes()).digest() for f in out.iterdir()})

            with TTFont(path) as tt:
                location = {"wght": 500}
                shaped = gm.shape_runs(path.read_bytes(), 1000, location, ["Mi", "M", "i"])
                self.assertEqual(
                    sum(g[1] for g in shaped["Mi"]),
                    sum(g[1] for s in ["M", "i"] for g in shaped[s]) - 40,
                )
                glyphs = tt.getGlyphSet(location=location)
                run = gm.outline_run(tt, glyphs, "M", shaped["M"])
                self.assertEqual(run.bounds[2] - run.bounds[0], 265)
                texts = ["Mimesia", gm.SEPARATOR, "Company"]
                shaped = gm.shape_runs(path.read_bytes(), 1000, location, texts)
                runs = [gm.outline_run(tt, glyphs, s, shaped[s]) for s in texts]
                mark = gm.compose(*runs, 125)
                self.assertEqual(mark.bounds[2], sum(r.bounds[2] - r.bounds[0] for r in runs) + 250)

            with self.assertRaisesRegex(ValueError, "Expected Myriad Variable"):
                gm.generate(path, root / "reject", list(gm.BRANDS), 0.125, 0.02,
                            "currentColor", False, False)

    def test_truetype(self):
        self.check_fixture(True)

    def test_cff2(self):
        self.check_fixture(False)


if __name__ == "__main__":
    unittest.main()
