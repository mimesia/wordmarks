# Mimesia wordmarks

A generator and collection of vector wordmarks for the Mimesia family of brands. The wordmarks complement the [Mimesia symbol](https://github.com/mimesia/logo).

## Wordmarks

<!-- wordmarks:start -->

| Wordmark | SVG |
| --- | --- |
| <img src="svg/mimesia-company.svg" alt="Mimesia · Company" height="32"> | [`mimesia-company.svg`](svg/mimesia-company.svg) |
| <img src="svg/mimesia-community.svg" alt="Mimesia · Community" height="32"> | [`mimesia-community.svg`](svg/mimesia-community.svg) |
| <img src="svg/mimesia-com.svg" alt="Mimesia · com" height="32"> | [`mimesia-com.svg`](svg/mimesia-com.svg) |
| <img src="svg/mimesia-nederland.svg" alt="Mimesia · Nederland" height="32"> | [`mimesia-nederland.svg`](svg/mimesia-nederland.svg) |
| <img src="svg/mimesia-gallery.svg" alt="Mimesia · Gallery" height="32"> | [`mimesia-gallery.svg`](svg/mimesia-gallery.svg) |
| <img src="svg/mimesia-church.svg" alt="Mimesia · Church" height="32"> | [`mimesia-church.svg`](svg/mimesia-church.svg) |
| <img src="svg/mimesia-radio.svg" alt="Mimesia · Radio" height="32"> | [`mimesia-radio.svg`](svg/mimesia-radio.svg) |
| <img src="svg/mimesia-casino.svg" alt="Mimesia · Casino" height="32"> | [`mimesia-casino.svg`](svg/mimesia-casino.svg) |
| <img src="svg/mimesia-world.svg" alt="Mimesia · World" height="32"> | [`mimesia-world.svg`](svg/mimesia-world.svg) |
| <img src="svg/mimesia-art.svg" alt="Mimesia · Art" height="32"> | [`mimesia-art.svg`](svg/mimesia-art.svg) |
| <img src="svg/mimesia-network.svg" alt="Mimesia · Network" height="32"> | [`mimesia-network.svg`](svg/mimesia-network.svg) |
| <img src="svg/mimesia-science.svg" alt="Mimesia · Science" height="32"> | [`mimesia-science.svg`](svg/mimesia-science.svg) |
| <img src="svg/mimesia-shop.svg" alt="Mimesia · Shop" height="32"> | [`mimesia-shop.svg`](svg/mimesia-shop.svg) |
| <img src="svg/mimesia-link.svg" alt="Mimesia · Link" height="32"> | [`mimesia-link.svg`](svg/mimesia-link.svg) |
| <img src="svg/mimesia-xyz.svg" alt="Mimesia · xyz" height="32"> | [`mimesia-xyz.svg`](svg/mimesia-xyz.svg) |
| <img src="svg/mimesia-30.svg" alt="Mimesia · 30" height="32"> | [`mimesia-30.svg`](svg/mimesia-30.svg) |
| <img src="svg/mimesia-app.svg" alt="Mimesia · App" height="32"> | [`mimesia-app.svg`](svg/mimesia-app.svg) |

<!-- wordmarks:end -->

These images reference the checked-in SVG files directly. Generating into the repository’s `svg/` directory also refreshes this gallery, including any extra wordmark SVGs. Review and commit the regenerated SVGs (and README if its gallery changes) to update the images on GitHub.

## Design

- Myriad Variable: upright by default; genuine Myriad Variable Italic for italic brand suffixes.
- Default variable axes: `wght=600`, `wdth=90` (90% design width, not SVG horizontal scaling). Both are configurable. Other axes use each face’s default.
- A glyph for the middle dot (U+00B7), with an equal **visible** gap of 0.15 em on either side. The gap is measured between the outlines, not the glyph advance widths.
- OpenType shaping and kerning via the desktop font system (Qt), or via HarfBuzz and fontTools when using a font file.
- One SVG per wordmark, with a common canvas height and baseline across the batch and width calculated individually.
- One outlined path per SVG, without text rendering, font resources or external dependencies. The accessible name is included as metadata.

## Generate

Use Python 3.10 or later. No font files are included or needed to display the generated SVGs. Generation requires a locally licensed Myriad Variable font, either installed in the desktop font system or available as an ordinary font file.

### Option A — Adobe Fonts / installed font (no font file required)

1. Open [Myriad Variable on Adobe Fonts](https://fonts.adobe.com/fonts/myriad-variable) and add the family to your Adobe account.
2. Open Creative Cloud desktop, go to **Fonts → Added fonts**, and choose **Install family** for Myriad Variable so third-party desktop applications can use it. Make sure both the upright and italic faces are installed. Stay signed in while generating the wordmarks.
3. Clone the repository and install the dependencies for the installed-font generator:

```sh
git clone https://github.com/mimesia/wordmarks.git
cd wordmarks
python -m pip install -r requirements-installed.txt
```

Check whether the desktop font system exposes Myriad's variable axes:

```sh
python generate_installed.py --list-fonts
```

Then generate the full family:

```sh
python generate_installed.py
```

A single suitable upright Myriad variable family is detected automatically; italic suffixes use its genuine italic variable face. If multiple families are available, use the exact installed family name printed by `--list-fonts`:

```sh
python generate_installed.py --family "Myriad VF"
```

The example family name may differ on your system. If the italic face appears as a separate desktop family, specify `--italic-family "Myriad VF Italic"` with the exact installed name. The script rejects static fonts, substituted fonts and synthesized italics, checks that the renderer responds to both design axes, and retains the same spacing, canvas, accessible labels and preview conventions as the file-based generator. Use `--wght`, `--wdth`, `--gap`, `--padding`, `--fill`, `--brand`, `--out` and `--no-preview` as below.

This method uses Qt 6.12's native desktop font system (DirectWrite on Windows; the platform font backend elsewhere). It shapes the requested wordmark strings and obtains their individual glyph-run outlines, without reading or copying Adobe's managed font files or accessing Typekit's web fonts. **Do not use a font from a web project as input.** See Adobe's [desktop font licensing FAQ](https://helpx.adobe.com/fonts/web/font-licensing/font-licensing.html) and [instructions for installing activated fonts](https://helpx.adobe.com/creative-cloud/apps/integration-with-other-apps/manage-fonts/install-fonts.html).

If the list is empty, the italic face is missing, or no `wght` and `wdth` axes are shown, check that the font was installed for use outside Adobe apps, then restart Creative Cloud and the script. Do not generate marks using a substitute font.

### Option B — local font file

If you have separately accessible, locally licensed Myriad Variable roman and italic `.otf` or `.ttf` files, the original HarfBuzz/fontTools generator remains available. Clone the repository and install its dependencies:

```sh
git clone https://github.com/mimesia/wordmarks.git
cd wordmarks
python -m pip install -r requirements.txt
```

Create a local `fonts/` directory and put both fonts there. Adapt the filenames to the ones you have:

```sh
python generate.py "fonts/MyriadVariableConcept.otf" --italic-font "fonts/MyriadVariableConcept-Italic.otf"
```

Both generators write 17 files into `svg/`, plus a local `svg/preview.html` proof sheet. Open the proof sheet in a browser to compare all wordmarks at the same height in two columns: black on white and white on [Mimesia Blue (`#2269ca`)](https://github.com/mimesia/blue/blob/master/scss/blue.scss). These proof-only colors reuse the same SVG files and do not alter their fill. On systems with a compatible native HarfBuzz library installed, the generator can use it when the Python binding is unavailable.

Both generators accept the same variable-axis and spacing options. The defaults are `--wght 600 --wdth 90 --gap 0.15`; weight and width must fall within the actual ranges of both selected faces. For example:

```sh
python generate_installed.py --wght 550 --wdth 95 --gap 0.16
```

`--weight` and `--width` are aliases for `--wght` and `--wdth`. The gap is measured between the visible outlines in em, on each side of the middle dot.

The default fill is `currentColor` (black when loaded as an external image, inherits from surrounding CSS when used as inline SVG). Explicitly specify a fill when needed:

```sh
python generate.py "fonts/MyriadVariableConcept.otf" --italic-font "fonts/MyriadVariableConcept-Italic.otf" --fill black
python generate.py "fonts/MyriadVariableConcept.otf" --italic-font "fonts/MyriadVariableConcept-Italic.otf" --wght 550 --wdth 95 --gap 0.16 --padding 0.01
python generate.py "fonts/MyriadVariableConcept.otf" --italic-font "fonts/MyriadVariableConcept-Italic.otf" --brand Studio
python generate.py --help
```

By default, the full batch is always regenerated. Added brands can affect the common vertical bounds; regenerate and review the entire family together. For reproducible output, use the same generator, font version, options, dependency versions and (for the installed-font generator) operating-system font backend. Both methods follow the same design rules but their rendered path coordinates may not be byte-identical.

## Brand suffix syntax

The shared `BRANDS` tuple in `generate.py` defines the default wordmarks. A suffix such as `Gallery` is upright; enclosing the entire suffix in underscores, as in `_xyz_`, requests the genuine italic face. Only the suffix is italic: “Mimesia” and the middle dot remain upright. The markers do not appear in the SVG or accessible label, and `mimesia-xyz.svg` retains its existing filename. Underscores within an otherwise unmarked suffix are literal. This is whole-suffix styling, not a general Markdown parser.

To append an italic brand for a new generation (without changing the default list):

```sh
python generate_installed.py --brand "_Studio_"
```

The file-based generator accepts the same `--brand` syntax. Both generators reject missing italic faces rather than simulate italics. Regenerate all 17 default wordmarks together when updating the design axes or styles.

## Use

Use the files as ordinary SVG images:

```html
<img src="svg/mimesia-gallery.svg" alt="Mimesia · Gallery" height="48">
```

### Composer

To install the generated SVGs in a PHP project, add the GitHub repository as a VCS repository and require the package:

```sh
composer config repositories.mimesia-wordmarks vcs https://github.com/mimesia/wordmarks.git
composer require mimesia/wordmarks:dev-main
```

The assets are installed in `vendor/mimesia/wordmarks/svg/` by default. No PHP dependencies, Python installation or font files are required to use them. To pick up newly committed wordmarks, run `composer update mimesia/wordmarks` in the consuming project.

See also the [deLogo Mimesia page](https://delogo.nl/mimesia).

## Test

```sh
python -m unittest discover -s tests
```

The tests create synthetic TrueType and CFF2 variable-font fixtures in temporary directories; no Myriad file is required. They verify configurable weight and width interpolation, input validation, true italic outlines, suffix parsing, kerning, inter-run spacing, 17 SVG outputs, common dimensions, accessible labels, paired preview colors, gallery synchronization, and deterministic reruns. Install `requirements-installed.txt` as well to run the Qt tests; they are skipped if Qt is unavailable.

## Font files and rights

The source font is a separately licensed asset and must never be added to this repository. Adobe Fonts activation can be used via the installed-font generator; no font files need to be located, extracted or copied. The `fonts/` directory and common font file extensions are ignored by Git. Keep any source fonts outside the published artwork directory. The generator and Mimesia artwork do not yet have a specified public licence in this repository.
