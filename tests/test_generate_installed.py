from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import unittest
import xml.etree.ElementTree as ET

from test_generate import make_font
try:
    import generate_installed as gi
except (ImportError, SystemExit):
    gi = None


@unittest.skipIf(gi is None, "Install requirements-installed.txt to test the installed-font backend")
class InstalledGeneratorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = gi.QGuiApplication.instance() or gi.QGuiApplication(["wordmark-tests"])

    def check_fixture(self, is_ttf: bool) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            # Register only a synthetic test font in the process's desktop font database.
            path = make_font(root, is_ttf)
            font_id = gi.QFontDatabase.addApplicationFont(str(path))
            self.assertGreaterEqual(font_id, 0)
            italic_path = make_font(root, is_ttf, italic=True)
            italic_id = gi.QFontDatabase.addApplicationFont(str(italic_path))
            self.assertGreaterEqual(italic_id, 0)
            try:
                family = gi.QFontDatabase.applicationFontFamilies(font_id)[0]
                font, resolved, axes = gi.installed_font(family, allow_other_font=True)
                self.assertEqual(axes["wght"].minimumValue(), 400)
                self.assertEqual(axes["wght"].maximumValue(), 800)
                gi.check_axes(font, resolved, axes)
                self.assertEqual(axes["wdth"].minimumValue(), 80)
                self.assertEqual(axes["wdth"].maximumValue(), 100)
                italic_font, italic_resolved, italic_axes = gi.installed_font(family, allow_other_font=True, italic=True)
                gi.check_axes(italic_font, italic_resolved, italic_axes)
                self.assertNotEqual(gi.outline_data(gi.shape_run(italic_font, italic_resolved, "xyz")),
                                    gi.outline_data(gi.shape_run(font, resolved, "xyz")))
                run = gi.shape_run(font, resolved, "M")
                self.assertAlmostEqual(run.boundingRect().width(), 290.0, delta=0.1)
                separate = sum(gi.shape_run(font, resolved, c).boundingRect().width() for c in "Mi")
                self.assertAlmostEqual(gi.shape_run(font, resolved, "Mi").boundingRect().width(),
                                       separate + 30.0, delta=0.1)
                runs = [gi.shape_run(font, resolved, t) for t in (gi.PREFIX, gi.SEPARATOR, "Company")]
                mark = gi.compose(*runs, gi.DEFAULT_GAP * gi.EM)
                self.assertAlmostEqual(mark.boundingRect().width(),
                                       sum(r.boundingRect().width() for r in runs) + 300, delta=0.1)

                out = root / "svg"
                args = (out, list(gi.BRANDS), gi.DEFAULT_GAP, gi.DEFAULT_PADDING, "currentColor")
                self.assertEqual(gi.generate_installed(*args, family=family, allow_other_font=True), 17)
                files = sorted(out.glob("*.svg"))
                self.assertEqual(len(files), 17)
                heights, widths = set(), set()
                for f in files:
                    node = ET.parse(f).getroot()
                    x, y, w, h = map(int, node.attrib["viewBox"].split())
                    self.assertEqual((x, y), (0, 0))
                    widths.add(w)
                    heights.add(h)
                    self.assertEqual([c.tag.split("}")[-1] for c in node], ["title", "path"])
                    self.assertEqual(node[0].text, node.attrib["aria-label"])
                    self.assertGreater(len(node[1].attrib["d"]), 100)
                    self.assertEqual(node[1].attrib["fill"], "currentColor")
                self.assertEqual(len(heights), 1)
                self.assertGreater(len(widths), 1)
                self.assertEqual(ET.parse(out / "mimesia-xyz.svg").getroot()[0].text, "Mimesia · xyz")
                proof = (out / "preview.html").read_text(encoding="utf-8")
                self.assertEqual(proof.count("<img "), 34)
                self.assertIn("background: #2269ca", proof)
                self.assertIn("filter: brightness(0) invert(1)", proof)
                for f in files:
                    self.assertEqual(proof.count(f'src="{f.name}"'), 2)
                self.assertEqual(len(list(out.iterdir())), 18)
                hashes = {f.name: hashlib.sha256(f.read_bytes()).digest() for f in out.iterdir()}
                gi.generate_installed(*args, family=family, allow_other_font=True)
                self.assertEqual(hashes, {f.name: hashlib.sha256(f.read_bytes()).digest() for f in out.iterdir()})
                custom, custom_family, custom_axes = gi.installed_font(
                    family, allow_other_font=True, wght=500, wdth=85)
                gi.check_axes(custom, custom_family, custom_axes, wght=500, wdth=85)
                self.assertAlmostEqual(gi.shape_run(custom, custom_family, "M").boundingRect().width(),
                                       255.0, delta=0.1)
                custom_args = (root / "custom", *args[1:])
                gi.generate_installed(*custom_args, family=family, allow_other_font=True,
                                      wght=500, wdth=85)
                for name in ("mimesia-company.svg", "mimesia-xyz.svg"):
                    self.assertNotEqual((out / name).read_bytes(), (root / "custom" / name).read_bytes())
                for coords, message in (({"wdth": 70}, "wdth=70"), ({"wght": 1000}, "wght=1000")):
                    with self.assertRaisesRegex(ValueError, message):
                        gi.generate_installed(*custom_args, family=family, allow_other_font=True, **coords)
                with self.assertRaisesRegex(ValueError, "Expected a Myriad family"):
                    gi.generate_installed(*args, family=family)
                with self.assertRaisesRegex(ValueError, "Missing glyphs"):
                    gi.shape_run(font, resolved, "🍎")
            finally:
                gi.QFontDatabase.removeApplicationFont(italic_id)
                gi.QFontDatabase.removeApplicationFont(font_id)

    def test_truetype(self):
        self.check_fixture(True)

    def test_cff2(self):
        self.check_fixture(False)


if __name__ == "__main__":
    unittest.main()
