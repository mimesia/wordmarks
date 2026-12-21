# Mimesia wordmarks

A generator and collection of vector wordmarks for the Mimesia family of brands. The wordmarks complement the [Mimesia symbol](https://github.com/mimesia/logo).

## Design

- Myriad Variable, upright (the font's default axis settings except weight).
- Variable weight: `wght=500`.
- A glyph for the middle dot (U+00B7), with an equal **visible** gap of 0.125 em on either side. The gap is measured between the outlines, not the glyph advance widths.
- OpenType shaping and kerning via HarfBuzz; outlines via fontTools.
- One SVG per wordmark, with a common canvas height and baseline across the batch and width calculated individually.
- One outlined path per SVG, without text rendering, font resources or external dependencies. The accessible name is included as metadata.

## Generate

Use Python 3.10 or later. You need your own locally licensed Myriad Variable `.otf` or `.ttf` file. No font files are included or needed to display the generated SVGs.

Clone the repository and install the dependencies:

```sh
git clone https://github.com/mimesia/wordmarks.git
cd wordmarks
python -m pip install -r requirements.txt
```

Create a local `fonts/` directory and put the font there. Adapt the filename to the one you have:

```sh
python generate.py "fonts/MyriadVariableConcept.otf"
```

The generator writes 17 files into `svg/`, plus a local `svg/preview.html` proof sheet. Open the proof sheet in a browser to compare all wordmarks at the same height. On systems with a compatible native HarfBuzz library installed, the generator can use it when the Python binding is unavailable.

The default fill is `currentColor` (black when loaded as an external image, inherits from surrounding CSS when used as inline SVG). Explicitly specify a fill when needed:

```sh
python generate.py "fonts/MyriadVariableConcept.otf" --fill black
python generate.py "fonts/MyriadVariableConcept.otf" --gap 0.10 --padding 0.01
python generate.py "fonts/MyriadVariableConcept.otf" --brand Studio
python generate.py --help
```

By default, the full batch is always regenerated. Added brands can affect the common vertical bounds; regenerate and review the entire family together. For reproducible output, use the same font file, options, and dependency versions.

## Wordmarks

| Wordmark | SVG |
| --- | --- |
| Mimesia · Company | `mimesia-company.svg` |
| Mimesia · Community | `mimesia-community.svg` |
| Mimesia · com | `mimesia-com.svg` |
| Mimesia · Nederland | `mimesia-nederland.svg` |
| Mimesia · Gallery | `mimesia-gallery.svg` |
| Mimesia · Church | `mimesia-church.svg` |
| Mimesia · Radio | `mimesia-radio.svg` |
| Mimesia · Casino | `mimesia-casino.svg` |
| Mimesia · World | `mimesia-world.svg` |
| Mimesia · Art | `mimesia-art.svg` |
| Mimesia · Network | `mimesia-network.svg` |
| Mimesia · Science | `mimesia-science.svg` |
| Mimesia · Shop | `mimesia-shop.svg` |
| Mimesia · Link | `mimesia-link.svg` |
| Mimesia · \_xyz\_ | `mimesia-xyz.svg` |
| Mimesia · 30 | `mimesia-30.svg` |
| Mimesia · App | `mimesia-app.svg` |

The `svg/` directory is prepared for the generated artwork. Do not commit substitute-font wordmarks: generate, review and commit the actual Myriad Variable outlines.

## Use

Once the artwork has been generated and committed, use the files as ordinary SVG images:

```html
<img src="svg/mimesia-gallery.svg" alt="Mimesia · Gallery" height="48">
```

See also the [deLogo Mimesia page](https://delogo.nl/mimesia).

## Test

```sh
python -m unittest discover -s tests
```

The tests create synthetic TrueType and CFF2 variable-font fixtures in temporary directories; no Myriad file is required. They verify the weight interpolation, kerning, inter-run spacing, 17 SVG outputs, common dimensions, accessible labels, and deterministic reruns.

## Font files and rights

The source font is a separately licensed asset and must never be added to this repository. The `fonts/` directory and common font file extensions are ignored by Git. Keep any source fonts outside the published artwork directory. The generator and Mimesia artwork do not yet have a specified public licence in this repository.
