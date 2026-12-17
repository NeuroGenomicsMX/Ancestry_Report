"""Generate per-sample ancestry admixture plots.

For each sample row in the TSV of participants (space separated), this script:
    <output-dir>/<ANC>/<IID>/<LANG>/<OTHER_ID>_<PLOT>_<MODE>.png

    LANG  ES | PT
    PLOT  table   figure coloured in horizontal bands (one band per
                  ancestry, height proportional to its admixture), table
                  panel on the left, stacked bar along the bottom
          circle  donut chart (one wedge per ancestry) with a grey figure
                  in the hole, callouts, and a table with proportional bars
    MODE  color          fill images from resources/color
          blackandwhite  fill images from resources/patterns

Fill images: one per ancestry in each folder, named by its code (AFR.png,
EAS.png, EUR.png, NAT.png, SAS.png). Each image is tiled to fill its shape,
so a pattern should repeat seamlessly; a plain-colour square works too.

Size: every PNG is made to print --width-cm wide at --dpi (default 18 cm at
300 dpi, which fits A4), and the DPI is stored in the file so Word and print
software place it at that size. For the sharpest result use a large
person.png and large pattern images; small ones are enlarged as cleanly as
possible.

Expected columns in TSV: IID, OTHER_ID, ANC, EUR, EAS, NAT, AFR, SAS

Requires Pillow (PIL) and a TrueType font available
"""

import csv
import os
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps
from pathlib import Path
from datetime import datetime
import argparse
import math
import numpy as np
from functools import lru_cache

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RESOURCES_ROOT = PROJECT_ROOT / "resources"

ANCESTRIES = ("EUR", "NAT", "AFR", "EAS", "SAS")
LANGUAGES = ("ES", "PT")
PLOT_TYPES = ("table", "circle")
COLOR_MODES = ("color", "blackandwhite")
REQUIRED_COLUMNS = ("IID", "OTHER_ID", "ANC") + ANCESTRIES

# ==========================================================================
# Text
# ==========================================================================
TEXTS = {
    "ES": {
        "names": {
            "AFR": "Africana",
            "EAS": "Asiática del Este",
            "SAS": "Asiática del Sur",
            "EUR": "Europea",
            "NAT": "Nativa Americana",
        },
        "total": "Total",
        "table_header": ("Componentes de ascendencia", "La estimación"),
        "circle_header": ("Componente de\nascendencia", "Estimación", "Representación\ngráfica"),
        "circle_center": ("Composición", "de su", "ascendencia", "genética"),
    },
    "PT": {
        "names": {
            "AFR": "Africana",
            "EAS": "Asiática do Leste",
            "SAS": "Asiática do Sul",
            "EUR": "Europeia",
            "NAT": "Nativa Americana",
        },
        "total": "Total",
        "table_header": ("Componentes de ancestralidade", "A estimativa"),
        "circle_header": ("Componente de\nancestralidade", "Estimativa", "Representação\ngráfica"),
        "circle_center": ("Composição", "da sua", "ancestralidade", "genética"),
    },
}

# ==========================================================================
# Shared parameters for plots
# ==========================================================================
TEXT_COLOR = (25, 25, 25)
PERCENT_DECIMALS = 1                # 30% (0) or 30.4% (1)
DECIMAL_SEP = "."                   # "." -> 90.9%   "," -> 90,9%
# Every ancestry that prints as more than 0.0% gets a callout and a bar label, and is
# drawn at least at a small minimum size (SIL_MIN_BAND, BAR_MIN_SEG, WEDGE_MIN_ARC) so
# it stays visible. The printed numbers are always the real values.
PATTERN_TILE_SCALE = 1.15           # size of the pattern in the plot (bigger = coarser)
PATTERN_EXTS = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp")

# ==========================================================================
# "table" plot: figure + table panel + bottom bar
# Layout measured from the reference figure. All sizes/positions are in
# reference-figure pixels (figure 1038 x 529, figure 154 x 389) and get
# multiplied by S = your figure height / 389.
# ==========================================================================
TABLE_ORDER = ["AFR", "EAS", "EUR", "NAT", "SAS"]   # bands top to bottom, table rows, bar segments
REF_W, REF_H, REF_SIL_H = 1038, 529, 389
TABLE_LINE_COLOR = (51, 51, 51)
BAND_GAP = 2                        # white gap between bands in the figure
SIL_OUTLINE_WIDTH = 1.5             # black outline around the figure (reference px; 0 = none)
SIL_OUTLINE_COLOR = (0, 0, 0)
SIL_MIN_BAND = 2                    # smallest visible band in the figure (reference px, besides the gap)
BAR_MIN_SEG = 4                     # smallest visible segment in the bottom bar (reference px, besides the gap)
TABLE_SUPERSAMPLE = 2               # drawn this many times bigger and shrunk at the end (smoother edges)

# ==========================================================================
# "circle" plot: donut + table
# Layout in reference pixels (figure height 500). The final PNG is
# OUTPUT_SCALE times bigger. Everything is drawn SUPERSAMPLE times bigger
# still and shrunk at the end, which smooths circles, wedges and lines.
# ==========================================================================
CIRCLE_ORDER = ["AFR", "EAS", "SAS", "EUR", "NAT"]  # wedges clockwise from 12 o'clock, table rows
CIRCLE_LINE_COLOR = (40, 40, 40)
PERSON_COLOR = (115, 115, 115)      # grey fill of the human figure
TOTAL_BAR_COLOR = (120, 120, 120)
HEADER_BG = (236, 236, 236)
TOTAL_BG = (224, 224, 224)
GRID_COLOR = (210, 210, 210)
TABLE_BORDER = (200, 200, 200)
CIRCLE_OUTLINE_WIDTH = 1.0          # thin outline around wedges, swatches and bars (0 = none)
CIRCLE_OUTLINE_COLOR = (60, 60, 60)
BAR_SCALE = "max"                   # "max": full bar = largest ancestry
                                    # "total": full bar = 100% (bars comparable across participants)
ALT_BOLD = 0.7                     # stroke used to embolden the font when no bold file is found

OUTPUT_SCALE = 1.5                  # set at run time from --width-cm and --dpi (see set_circle_scale)
SUPERSAMPLE = 2
R = OUTPUT_SCALE * SUPERSAMPLE      # drawing pixels per reference pixel

CANVAS_H = 500
MARGIN = 20

DONUT_CENTER = (300, 250)
R_OUT, R_IN = 190, 112              # outer / inner radius of the donut
WEDGE_GAP = 3                       # white gap between wedges
WEDGE_MIN_ARC = 5                   # smallest visible wedge, measured at the callout dot (reference px, besides the gap)
MARKER_POS = 0.6                    # callout dot across the ring: 0 = inner edge, 1 = outer edge
LABEL_OFFSET = 26                   # callout labels sit this far outside the ring
LABEL_MIN_ANGLE = 20                # minimum angle (degrees) between two callout labels
LABEL_CENTER_ZONE = 0.22            # labels this close to 12 / 6 o'clock are centred above / below
CALLOUT_FONT = 24

PERSON_H, PERSON_MAX_W = 92, 110    # size of the grey figure in the hole
CENTER_FONT, CENTER_LINE_H, CENTER_GAP = 16.5, 21, 10

TABLE_X0 = 612                      # left edge of the table
TABLE_HEADER_H, TABLE_ROW_H = 66, 62
TABLE_RADIUS = 14
TABLE_PAD = 14
SWATCH_D = 40                       # diameter of the circle swatch
BAR_COL_W, BAR_H, BAR_PAD = 150, 22, 16
BAR_MIN_W = 5                       # smallest bar drawn (so 1% still shows its pattern)
HEADER_FONT, NAME_FONT, PCT_FONT, TOTAL_FONT = 15, 15, 22, 19


def set_circle_scale(output_scale):
    """Final circle-plot pixels per reference pixel (drawing happens SUPERSAMPLE times bigger)."""
    global OUTPUT_SCALE, R
    OUTPUT_SCALE = output_scale
    R = OUTPUT_SCALE * SUPERSAMPLE


def px(v):
    """Circle plot: reference px -> drawing px (float)."""
    return v * R


def ipx(v):
    """Circle plot: reference px -> drawing px (int)."""
    return int(round(v * R))


# ==========================================================================
# Arguments, paths, input
# ==========================================================================
def parse_args():
    parser = argparse.ArgumentParser(description="Generate per-sample ancestry admixture plots")
    parser.add_argument("--dataset", type = Path, required = True,
                        help = "TSV dataset of participants separated by space. Columns: IID, OTHER_ID, ANC, EUR, EAS, NAT, AFR, SAS")
    parser.add_argument("--image", type = Path, default = RESOURCES_ROOT / "person.png",
                        help = "Silhoutte image to design plot. Default: resources/person.png")
    parser.add_argument("--font", type = Path, default=RESOURCES_ROOT / "Montserrat-Medium.TTF",
                        help = "Font for plot. Default: resources/Montserrat-Medium.TTF")
    parser.add_argument("--font-bold", type=Path, default=None,
                        help = "Bold font for the circle plot. Default: a '...-Bold' file next to --font if present, otherwise --font drawn thicker")
    parser.add_argument("--colors", type=Path, default=RESOURCES_ROOT / "color",
                        help = "Folder with colour fill images AFR.png, EAS.png, SAS.png, EUR.png, NAT.png. Default: resources/color")
    parser.add_argument("--patterns", type=Path, default=RESOURCES_ROOT / "patterns",
                        help = "Folder with black-and-white pattern images AFR.png, EAS.png, SAS.png, EUR.png, NAT.png. Default: resources/patterns")
    parser.add_argument("--width-cm", type=float, default=18.0,
                        help = "Printed width of each figure in cm (A4 is 21 cm wide). Default: 18")
    parser.add_argument("--dpi", type=int, default=300,
                        help = "Print resolution; the PNG gets width-cm / 2.54 * dpi pixels and this DPI tag. Default: 300")
    parser.add_argument("--output-dir", type=Path, default=None,
                        help = "Directory where results are saved. Default: Outputs/run_<timestamp>")
    parser.add_argument("--languages", nargs="+", choices=LANGUAGES, default=list(LANGUAGES),
                        help = "Languages to produce. Default: ES PT")
    parser.add_argument("--plot-types", nargs="+", choices=PLOT_TYPES, default=list(PLOT_TYPES),
                        help = "Plot types to produce. Default: table circle")
    parser.add_argument("--color-modes", nargs="+", choices=COLOR_MODES, default=list(COLOR_MODES),
                        help = "Directory where results are saved. Default: Outputs/<timestamp>")
    return parser.parse_args()

def resolve_output_dir(output_dir_arg):
    """Returns output directory if it was not specified."""

    # Use user Output directory name
    if output_dir_arg is not None:
        return output_dir_arg if output_dir_arg.is_absolute() else PROJECT_ROOT / output_dir_arg

    # Generate Output directory with timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return PROJECT_ROOT / "Outputs" / f"run_{timestamp}"

def read_samples(path):
    """Yield one dict per participant. Tab-separated if the header has tabs, otherwise any whitespace."""
    with open(path, newline="") as f:
        lines = (line.rstrip("\r\n") for line in f)
        lines = (line for line in lines if line.strip())
        header_line = next(lines, None)
        if header_line is None:
            return
        split = (lambda s: [x.strip() for x in s.split("\t")]) if "\t" in header_line else str.split
        header = split(header_line)
        missing = [c for c in REQUIRED_COLUMNS if c not in header]
        if missing:
            raise ValueError(f"Missing column(s) in {path}: {', '.join(missing)}")
        for line in lines:
            yield dict(zip(header, split(line)))


def find_bold(font_path):
    """Bold file next to the regular one (Montserrat-Medium.TTF -> Montserrat-Bold.TTF), if any."""
    stem = font_path.stem.lower()
    for word in ("medium", "regular", "light"):
        if word in stem:
            target = stem.replace(word, "bold")
            for f in font_path.parent.iterdir():
                if f.stem.lower() == target and f.suffix.lower() in (".ttf", ".otf"):
                    return f
    return None


# ==========================================================================
# Functions to define text, fill images with patterns/colors
# ==========================================================================
def fmt_pct(prop):
    """0.909 -> '90.9%'"""
    return f"{prop * 100:.{PERCENT_DECIMALS}f}".replace(".", DECIMAL_SEP) + "%"


def is_shown(prop):
    """True if the value prints as more than 0 (0.1% or more with 1 decimal)."""
    return float(f"{prop * 100:.{PERCENT_DECIMALS}f}") > 0


def draw_fractions(proportionDict, ancestryOrder, min_frac):
    """Share of the shape (band height, bar length, wedge angle) for each ancestry.

    Proportional to the real values, except that an ancestry printed as more
    than 0 gets at least `min_frac` so it can be seen; that extra space comes
    out of the largest ancestry. Only the drawing uses this; labels show the
    real values.
    """
    total = sum(max(proportionDict[a], 0.0) for a in ancestryOrder) or 1.0
    fracs = {a: max(proportionDict[a], 0.0) / total for a in ancestryOrder}
    extra = 0.0
    for a in ancestryOrder:
        if is_shown(proportionDict[a]) and fracs[a] < min_frac:
            extra += min_frac - fracs[a]
            fracs[a] = min_frac
    fracs[max(ancestryOrder, key=fracs.get)] -= extra
    return fracs


@lru_cache(maxsize=None)
def _truetype(path, size):
    return ImageFont.truetype(path, size)


def draw_text(draw, xy, text, fnt, anchor="lm", fill=TEXT_COLOR, spacing=4):
    """fnt = (font, stroke). Multi-line text is centred, with `spacing` between lines."""
    extra = {"spacing": spacing, "align": "center"} if "\n" in text else {}
    draw.text(xy, text, font=fnt[0], fill=fill, anchor=anchor,
              stroke_width=fnt[1], stroke_fill=fill, **extra)


def text_width(draw, text, fnt):
    """Width of the widest line."""
    return max(draw.textlength(line, font=fnt[0]) for line in text.split("\n")) + 2 * fnt[1]


def load_tiles(folder):
    """Fill image for each ancestry (<folder>/AFR.png, EAS.png, ...), flattened onto white."""
    tiles = {}
    for anc in ANCESTRIES:
        found = [Path(folder) / (anc + ext) for ext in PATTERN_EXTS if (Path(folder) / (anc + ext)).exists()]
        if not found:
            raise FileNotFoundError(f"Fill image not found: {Path(folder) / anc}.png")
        tile = Image.open(found[0]).convert("RGBA")
        tiles[anc] = Image.alpha_composite(Image.new("RGBA", tile.size, "white"), tile).convert("RGB")
    return tiles


def tiled(tile, width, height):
    """width x height image made by repeating the tile from the top-left corner."""
    reps = (-(-height // tile.height), -(-width // tile.width), 1)
    return Image.fromarray(np.tile(np.asarray(tile), reps)[:height, :width])


def scale_tile(tile, f):
    """Resize a fill image by factor f, keeping it seamless and sharp.

    The tile is resized as part of a 3 x 3 mosaic so its edges join up. When
    enlarging a tile with few colours (a drawn pattern), the smooth enlargement
    is snapped back to the tile's own colours, which gives crisp, smooth edges
    instead of a blurry pattern. Tiles with many colours are sharpened instead.
    """
    nw, nh = max(1, round(tile.width * f)), max(1, round(tile.height * f))
    mosaic = tiled(tile, 3 * tile.width, 3 * tile.height)
    big = mosaic.resize((3 * nw, 3 * nh), Image.LANCZOS).crop((nw, nh, 2 * nw, 2 * nh))
    if f <= 1:
        return big
    colors = tile.getcolors(16)
    if colors is None:
        return big.filter(ImageFilter.UnsharpMask(radius=0.5 * f, percent=100, threshold=2))
    arr = np.asarray(big, dtype=np.float32)
    best = np.full(arr.shape[:2], np.inf, dtype=np.float32)
    out = np.zeros(arr.shape, dtype=np.uint8)
    for _, c in colors:
        d = ((arr - np.array(c, dtype=np.float32)) ** 2).sum(axis=2)
        closer = d < best
        best[closer] = d[closer]
        out[closer] = c
    return Image.fromarray(out)


def figure_mask(path):
    """Shape of the person as an L mask: the alpha channel, or the dark pixels if the image has no transparency."""
    img = Image.open(path)
    if "A" in img.getbands() or "transparency" in img.info:
        mask = img.convert("RGBA").getchannel("A")
        if mask.getextrema()[0] < 255:
            return mask
    return ImageOps.invert(img.convert("L"))


def resize_mask(mask, size):
    """Resize a mask. When enlarging, the smooth enlargement is cut at 50% so the edge stays sharp
    (it gets anti-aliased again when the finished figure is shrunk from its drawing size)."""
    out = mask.resize(size, Image.LANCZOS)
    if size[1] > mask.height:
        out = out.point(lambda v: 255 if v >= 128 else 0)
    return out


# ==========================================================================
# "table" plot
# ==========================================================================
def table_font(font_path, size, S, bold=False):
    """(font, stroke). Bold = the same font drawn with a stroke of 1 reference px."""
    return _truetype(str(font_path), size), (max(1, round(S)) if bold else 0)


def load_figure(path, height):
    """The person as an RGBA image `height` px tall (only the alpha channel is used)."""
    mask = figure_mask(path)
    width = max(1, round(mask.width * height / mask.height))
    sil = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    sil.putalpha(resize_mask(mask, (width, height)))
    return sil


def figure_outline(ref):
    """Black ring along the edge of the figure, as an RGBA layer (None if no outline)."""
    width, height = ref.size
    w = round(SIL_OUTLINE_WIDTH * height / REF_SIL_H)
    if w <= 0:
        return None
    alpha = Image.new("L", (width + 2 * (w + 1), height + 2 * (w + 1)), 0)
    alpha.paste(ref.getchannel("A"), (w + 1, w + 1))
    ring = ImageChops.subtract(alpha, alpha.filter(ImageFilter.MinFilter(2 * w + 1)))
    ring = ring.crop((w + 1, w + 1, w + 1 + width, w + 1 + height))
    outline = Image.new("RGBA", ref.size, SIL_OUTLINE_COLOR + (0,))
    outline.putalpha(ring)
    return outline


def figure_fills(ref, tiles, ancestryOrder):
    """Per ancestry, its pattern covering the whole figure (H x W x 3 array). tiles: from scale_tile."""
    return {anc: np.asarray(tiled(tiles[anc], ref.width, ref.height)) for anc in ancestryOrder}


def paint_figure(ref_arr, proportionDict, fills, outline, ancestryOrder):
    """Recolour the figure in ancestry-proportional horizontal bands.

    Top to bottom in ancestryOrder, each ancestry gets its share of the rows
    (see draw_fractions: tiny ancestries get a minimum visible band) filled
    with its pattern. Pixels outside the figure (alpha 0) stay
    transparent, and a white gap separates consecutive bands.

    Args:
        refName: path to the source PNG (a silhouette / "person" image).
        proportionDict: ancestry code -> fraction of image height (0-1).
        fills: from figure_fills.
        outline: from figure_outline.
        ancestryOrder: Order in which ancestries will be shown

    Returns:
        A new RGBA PIL.Image with each band colored per its ancestry.
    """

    # Save picture
    # Save width and height of picture
    height, width = ref_arr.shape[:2]
    alpha = ref_arr[:, :, 3]
    out = np.zeros((height, width, 4), np.uint8)
    S = height / REF_SIL_H
    gap = round(BAND_GAP * S)

    # Bands span the figure itself (top of head to feet), not empty margins of the image
    filled = np.where(alpha.max(axis=1) > 0)[0]
    y0, y1 = (int(filled[0]), int(filled[-1]) + 1) if filled.size else (0, height)
    span = y1 - y0

    fracs = draw_fractions(proportionDict, ancestryOrder, (BAND_GAP + SIL_MIN_BAND) * S / span)
    baseline, cumulative, bands = y0, 0.0, {}

    # For every ancestry, 
    for anc in ancestryOrder:
        cumulative += fracs[anc]
        numRow = y0 + min(int(round(span * cumulative)), span) - baseline   # no leftover rows at the bottom
        if numRow > 0:
            bands[anc] = (baseline + (gap if baseline > y0 else 0), baseline + numRow)
            rows = slice(baseline, baseline + numRow)
            a = alpha[rows]
            block = np.dstack([fills[anc][rows], a])
            empty = a == 0
            if baseline > y0:           # white gap at the top of every band except the first
                empty[:gap] = True
            block[empty] = (255, 255, 255, 0)
            out[rows] = block
        baseline += numRow

    img = Image.fromarray(out)
    if outline is not None:
        img = Image.alpha_composite(img, outline)
    return img, bands


def table_panel(proportionDict, tiles, height, font_path, texts, ancestryOrder):
    """Table: pattern swatch, ancestry name and percentage per row, plus total.

    `height` is the figure's height, so the panel matches it.
    """
    S = height / REF_SIL_H
    px = lambda v: int(round(v * S))

    width, rowH = px(576), 368 * S / 7          # header + 5 ancestries + total
    divider = px(400)                           # line between the two columns

    # Creates image in RGBA format, with the accorded measures and white
    panel = Image.new("RGB", (width, px(368)), "white")
    draw = ImageDraw.Draw(panel)

    f_header = table_font(font_path, px(20), S, bold=True)
    f_name = table_font(font_path, px(22), S)
    f_pct = table_font(font_path, px(29), S, bold=True)
    line_w = max(1, px(1))

    # Grey header and total rows
    draw.rectangle((0, 0, width, rowH), fill=(227, 227, 227))
    draw.rectangle((0, 6 * rowH, width, px(368)), fill=(230, 230, 230))

    header = texts["table_header"]
    draw_text(draw, (px(19), rowH / 2), header[0], f_header)
    draw_text(draw, ((divider + width) / 2, rowH / 2), header[1], f_header, anchor="mm")

    for i, anc in enumerate(ancestryOrder):
        top = (i + 1) * rowH
        mid = top + rowH / 2
        sw, sh = px(70), px(30)
        panel.paste(tiled(tiles[anc], sw, sh), (px(19), int(round(mid - sh / 2))))
        draw_text(draw, (px(124), mid), texts["names"][anc], f_name)
        draw_text(draw, ((divider + width) / 2, mid), fmt_pct(proportionDict[anc]), f_pct, anchor="mm")
        # Line under the row (the last one sits on top of the total row)
        draw.line((0, top + rowH, width, top + rowH), fill=(222, 222, 222), width=line_w)

    total = sum(proportionDict[anc] for anc in ancestryOrder)
    draw_text(draw, (px(127), 6.5 * rowH), texts["total"], f_pct)
    draw_text(draw, ((divider + width) / 2, 6.5 * rowH), fmt_pct(total), f_pct, anchor="mm")

    # Column divider and outer border
    draw.line((divider, 0, divider, px(368)), fill=(222, 222, 222), width=line_w)
    draw.rectangle((0, 0, width - 1, px(368) - 1), outline=(217, 217, 217), width=line_w)
    return panel


def callout_fonts(S, font_path):
    """(percent font, name font) for the labels next to the figure."""
    return (table_font(font_path, round(20 * S), S, bold=True),
            table_font(font_path, round(18 * S), S))


def callout_label_x(S, sil_x, sil_w):
    """x where the callout labels start."""
    return max(852 * S, sil_x + sil_w + 46 * S)


def table_callouts(canvas, plot_img, bands, origin, proportionDict, font_path, names, ancestryOrder):
    """Marker on each band + line to "<pct> <name>" on the right of the figure.
    Every ancestry printed as more than 0 gets a callout.
    """
    S = plot_img.height / REF_SIL_H
    px = lambda v: v * S
    draw = ImageDraw.Draw(canvas)
    alpha = np.array(plot_img)[:, :, 3] > 0
    ox, oy = origin

    f_pct, f_name = callout_fonts(S, font_path)
    label_x = callout_label_x(S, ox, plot_img.width)

    candidates = [anc for anc in ancestryOrder if is_shown(proportionDict[anc]) and anc in bands]

    # Marker: on the band's widest part (e.g. shoulders rather than head),
    # as close to the band middle as possible, ~70% across the figure
    shown, markers = [], []
    for anc in candidates:
        top, bottom = bands[anc]
        widths = alpha[top:bottom].sum(axis=1)
        if widths.size == 0 or widths.max() == 0:   # band has no visible pixels (e.g. empty image margin)
            continue
        shown.append(anc)
        rows = [top + i for i in np.where(widths >= 0.9 * widths.max())[0]]
        row = min(rows, key=lambda r: abs(r - (top + bottom - 1) / 2))
        cols = np.where(alpha[row])[0]
        col = cols[np.argmin(np.abs(cols - 0.69 * plot_img.width))]
        left, right = col, col                                  # keep marker inside its body part
        while left - 1 in cols: left -= 1
        while right + 1 in cols: right += 1
        col = min(max(col, left + px(8)), right - px(8)) if right - left > px(16) else (left + right) / 2
        markers.append((ox + col, oy + row + 0.5, bottom - top))

    # Labels start level with their marker, then get pushed apart
    min_gap = px(44)
    ys = [m[1] for m in markers]
    for i in range(1, len(ys)):
        ys[i] = max(ys[i], ys[i - 1] + min_gap)
    if ys:
        ys[-1] = min(ys[-1], oy + plot_img.height - px(10))
    for i in range(len(ys) - 2, -1, -1):
        ys[i] = min(ys[i], ys[i + 1] - min_gap)

    line_w = max(1, round(px(2)))
    for anc, (mx, my, bandH), ly in zip(shown, markers, ys):
        # White ring + dark centre; smaller on thin bands so it stays inside them
        r_out = min(px(6), max(px(3), bandH / 2))
        r_in = r_out * 0.63
        end = (label_x - px(7), ly)
        if abs(ly - my) < 1:
            draw.line((mx, my, end[0], my), fill=TABLE_LINE_COLOR, width=line_w)
        else:
            knee = (label_x - px(16), ly)
            draw.line([(mx, my), knee, end], fill=TABLE_LINE_COLOR, width=line_w, joint="curve")
        draw.ellipse((mx - r_out, my - r_out, mx + r_out, my + r_out), fill="white")
        draw.ellipse((mx - r_in, my - r_in, mx + r_in, my + r_in), fill=TABLE_LINE_COLOR)

        pct = fmt_pct(proportionDict[anc])
        draw_text(draw, (label_x, ly), pct, f_pct)
        draw_text(draw, (label_x + text_width(draw, pct, f_pct) + px(6), ly), names[anc], f_name)


def table_bar(canvas, proportionDict, tiles, S, font_path, ancestryOrder):
    """Stacked patterned bar along the bottom, percentage above each segment."""
    px = lambda v: v * S
    draw = ImageDraw.Draw(canvas)
    x0, x1 = px(25), px(1001)
    top, bottom = round(px(476)), round(px(517))
    gap = max(1, round(px(3)))
    f_pct = table_font(font_path, round(px(20)), S, bold=True)

    fracs = draw_fractions(proportionDict, ancestryOrder, (3 + BAR_MIN_SEG) / (1001 - 25))
    cumulative, left = 0.0, round(x0)
    labels = []   # [text, width, segment centre]
    for anc in ancestryOrder:
        cumulative += fracs[anc]
        right = round(x0 + (x1 - x0) * cumulative)
        segW = right - left - (gap if right < round(x1) else 0)
        if segW >= 1:
            canvas.paste(tiled(tiles[anc], segW, bottom - top), (left, top))
            if is_shown(proportionDict[anc]):
                pct = fmt_pct(proportionDict[anc])
                labels.append([pct, text_width(draw, pct, f_pct), left + segW / 2])
        left = right

    # Place labels centred over their segments; where neighbours would overlap
    # (small segments), group them and spread them side by side around the
    # group's centre, staying inside the bar.
    space = px(8)
    groups = []   # each: [start_x, total_width, members]
    for lab in labels:
        groups.append([lab[2] - lab[1] / 2, lab[1], [lab]])
        while len(groups) > 1 and groups[-2][0] + groups[-2][1] + space > groups[-1][0]:
            g2 = groups.pop()
            g1 = groups.pop()
            members = g1[2] + g2[2]
            width = sum(m[1] for m in members) + space * (len(members) - 1)
            # start so that labels sit, on average, over their own segments
            offsets, off = [], 0.0
            for m in members:
                offsets.append(off + m[1] / 2)
                off += m[1] + space
            start = sum(m[2] - o for m, o in zip(members, offsets)) / len(members)
            groups.append([start, width, members])
    label_y = px(458)
    for start, width, members in groups:
        start = min(max(start, x0), x1 - width)
        for text, w, seg_centre in members:
            centre = start + w / 2
            draw_text(draw, (centre, label_y), text, f_pct, anchor="mm")
            # Label pushed away from its segment: short line down to the segment
            if abs(centre - seg_centre) > px(4):
                draw.line((centre, label_y + px(12), seg_centre, top - px(2)),
                          fill=TABLE_LINE_COLOR, width=max(1, round(px(1.2))))
            start += w + space


def table_layout_width(font_path, sil_aspect, languages):
    """Width of the table figure in reference px, wide enough for the longest possible
    callout label ("100.0%" + longest name) in any language, so all figures share one size."""
    S = 4                                       # measure with big fonts for accuracy
    f_pct, f_name = callout_fonts(S, font_path)
    measure = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    pct_w = text_width(measure, fmt_pct(1), f_pct)
    name_w = max(text_width(measure, TEXTS[lang]["names"][a], f_name) for lang in languages for a in ANCESTRIES)
    label_x = callout_label_x(1, 650, sil_aspect * REF_SIL_H)
    return max(REF_W, label_x + (pct_w + name_w) / S + 6 + 12)


def render_table(proportionDict, sil_img, bands, tiles, font_path, texts, ancestryOrder, layout_w):
    """Table (left), banded figure + callouts (right), bar (bottom).

    Drawn at the figure's scale, which is TABLE_SUPERSAMPLE times the
    final size, then shrunk (this smooths lines, circles and edges).
    layout_w: figure width in reference px (table_layout_width).
    """
    S = sil_img.height / REF_SIL_H
    panel = table_panel(proportionDict, tiles, sil_img.height, font_path, texts, ancestryOrder)

    sil_x, sil_y = round(650 * S), round(19 * S)
    combined_width = round(layout_w * S)
    height = round(REF_H * S)

    combined = Image.new("RGBA", (combined_width, height), (255, 255, 255, 255))
    combined.paste(panel, (round(23 * S), round(22 * S)))
    combined.paste(sil_img, (sil_x, sil_y), sil_img)
    table_callouts(combined, sil_img, bands, (sil_x, sil_y), proportionDict, font_path, texts["names"], ancestryOrder)
    table_bar(combined, proportionDict, tiles, S, font_path, ancestryOrder)

    new_size = (round(combined.width / TABLE_SUPERSAMPLE), round(combined.height / TABLE_SUPERSAMPLE))
    return combined.convert("RGB").resize(new_size, Image.LANCZOS)


# ==========================================================================
# "circle" plot
# ==========================================================================
def circle_font(fonts, size, bold=False):
    """(font, stroke) at drawing scale. fonts = (regular_path, bold_path or None)."""
    regular, bold_file = fonts
    if bold and bold_file:
        return _truetype(str(bold_file), ipx(size)), 0
    stroke = max(1, round(ALT_BOLD * R)) if bold else 0
    return _truetype(str(regular), ipx(size)), stroke


def circle_tiles(tiles):
    """Fill images resized to the circle plot's drawing scale."""
    return {anc: scale_tile(tile, PATTERN_TILE_SCALE * R) for anc, tile in tiles.items()}


def fill_shape(canvas, mask, xy, tile=None, color=None):
    """Paint the shape `mask` (L image) at xy with a fill tile or a flat colour, plus outline."""
    bbox = mask.getbbox()
    if bbox is None:
        return
    mask = mask.crop(bbox)
    x, y = xy[0] + bbox[0], xy[1] + bbox[1]
    w, h = mask.size
    canvas.paste(color if tile is None else tiled(tile, w, h), (x, y), mask)

    ow = round(CIRCLE_OUTLINE_WIDTH * R)
    if ow > 0:
        pad = ow + 1
        m = ImageOps.expand(mask, pad, 0)
        ring = ImageChops.subtract(m, m.filter(ImageFilter.MinFilter(2 * ow + 1)))
        canvas.paste(CIRCLE_OUTLINE_COLOR, (x, y), ring.crop((pad, pad, pad + w, pad + h)))


def load_person(path):
    """figure as a mask (shape = opaque/dark pixels), sized for the donut hole."""
    mask = figure_mask(path)
    bbox = mask.getbbox()
    if bbox:
        mask = mask.crop(bbox)
    f = min(px(PERSON_H) / mask.height, px(PERSON_MAX_W) / mask.width)
    return resize_mask(mask, (max(1, round(mask.width * f)), max(1, round(mask.height * f))))


def draw_donut(canvas, proportionDict, tiles, ancestryOrder):
    """Patterned wedges, clockwise from 12 o'clock, in ancestryOrder.

    Returns a dict ancestry -> (start, end) as fractions of the full circle.
    """
    cx, cy = px(DONUT_CENTER[0]), px(DONUT_CENTER[1])
    ro, ri = px(R_OUT), px(R_IN)
    size = int(math.ceil(2 * ro)) + 4
    ox, oy = int(round(cx - size / 2)), int(round(cy - size / 2))
    lx, ly = cx - ox, cy - oy                  # centre inside the local masks

    r_mark = R_IN + MARKER_POS * (R_OUT - R_IN)
    fracs = draw_fractions(proportionDict, ancestryOrder, (WEDGE_GAP + WEDGE_MIN_ARC) / (2 * math.pi * r_mark))
    shown = [(a, fracs[a]) for a in ancestryOrder if fracs[a] > 0]

    # White radial gaps on the wedge boundaries
    gap = Image.new("L", (size, size), 0)
    if len(shown) > 1:
        gd = ImageDraw.Draw(gap)
        cum = 0.0
        for _, frac in shown:
            t = 2 * math.pi * cum
            s, c = math.sin(t), -math.cos(t)
            gd.line([(lx + (ri - 4) * s, ly + (ri - 4) * c), (lx + (ro + 4) * s, ly + (ro + 4) * c)],
                    fill=255, width=ipx(WEDGE_GAP))
            cum += frac

    wedges, cum = {}, 0.0
    for anc, frac in shown:
        m = Image.new("L", (size, size), 0)
        d = ImageDraw.Draw(m)
        box = (lx - ro, ly - ro, lx + ro, ly + ro)
        if frac >= 0.99999:
            d.ellipse(box, fill=255)
        else:   # PIL angles start at 3 o'clock; -90 starts the circle at 12 o'clock
            d.pieslice(box, -90 + 360 * cum, -90 + 360 * (cum + frac), fill=255)
        d.ellipse((lx - ri, ly - ri, lx + ri, ly + ri), fill=0)
        fill_shape(canvas, ImageChops.subtract(m, gap), (ox, oy), tile=tiles[anc])
        wedges[anc] = (cum, cum + frac)
        cum += frac
    return wedges


def spread_angles(thetas, gap):
    """Move label angles apart so neighbours are at least `gap` apart, each as little as possible.

    Labels that would collide are grouped and spaced evenly around the
    group's average position. Angles are radians, clockwise from 12 o'clock.
    """
    n = len(thetas)
    if n < 2:
        return list(thetas)
    two_pi = 2 * math.pi
    order = sorted(range(n), key=lambda i: thetas[i])
    t = [thetas[i] for i in order]
    # Start the chain right after the widest empty arc, so groups never wrap around 12 o'clock
    free = [(t[(k + 1) % n] - t[k]) % two_pi for k in range(n)]
    s = (max(range(n), key=free.__getitem__) + 1) % n
    idx = order[s:] + order[:s]
    want = [thetas[i] for i in idx]
    for k in range(1, n):
        while want[k] < want[k - 1]:
            want[k] += two_pi

    groups = []                                # each: [first angle, [positions in idx]]
    for k in range(n):
        groups.append([want[k], [k]])
        while len(groups) > 1 and groups[-2][0] + gap * len(groups[-2][1]) > groups[-1][0]:
            g2, g1 = groups.pop(), groups.pop()
            members = g1[1] + g2[1]
            start = sum(want[m] - gap * j for j, m in enumerate(members)) / len(members)
            groups.append([start, members])

    out = [0.0] * n
    for start, members in groups:
        for j, m in enumerate(members):
            out[idx[m]] = start + gap * j
    return out


def circle_callouts(canvas, proportionDict, wedges, fonts, ancestryOrder):
    """Dot on each wedge + line to its percentage outside the donut.

    Each label sits outside the ring in the direction of its wedge: to the
    right or left of the line on the sides, centred above/below it near
    12 and 6 o'clock. Labels of small neighbouring wedges are fanned out.
    """
    draw = ImageDraw.Draw(canvas)
    cx, cy = DONUT_CENTER
    r_mark = R_IN + MARKER_POS * (R_OUT - R_IN)
    f_pct = circle_font(fonts, CALLOUT_FONT, bold=True)

    items = []
    for anc in ancestryOrder:
        # Get the proportion
        if is_shown(proportionDict[anc]) and anc in wedges:
            t0, t1 = wedges[anc]
            items.append((anc, math.pi * (t0 + t1), t1 - t0))   # mid angle (radians, clockwise from 12)
    phis = spread_angles([it[1] for it in items], math.radians(LABEL_MIN_ANGLE))

    line_w = max(1, ipx(2))
    for (anc, theta, frac), phi in zip(items, phis):
        s, c = math.sin(theta), -math.cos(theta)
        mx, my = cx + r_mark * s, cy + r_mark * c
        ex, ey = cx + (R_OUT + 8) * s, cy + (R_OUT + 8) * c

        ls, lc = math.sin(phi), -math.cos(phi)
        if abs(ls) < LABEL_CENTER_ZONE:        # near 12 / 6 o'clock: centred above / below the line end
            r_end = R_OUT + 14
            x, y = cx + r_end * ls, cy + r_end * lc
            text_xy, anchor = (x, y + 2) if lc > 0 else (x, y - 2), ("mt" if lc > 0 else "mb")
        else:                                  # sides: text to the right / left of the line end
            r_end = R_OUT + LABEL_OFFSET
            x, y = cx + r_end * ls, cy + r_end * lc
            text_xy, anchor = (x + 6 * (1 if ls > 0 else -1), y), ("lm" if ls > 0 else "rm")

        draw.line([(px(mx), px(my)), (px(ex), px(ey)), (px(x), px(y))],
                  fill=CIRCLE_LINE_COLOR, width=line_w, joint="curve")
        # White ring + dark centre; smaller on thin wedges so it stays inside them
        arc = frac * 2 * math.pi * r_mark - WEDGE_GAP
        r_out = min(6, max(3, arc / 2))
        r_in = r_out * 0.6
        draw.ellipse((px(mx - r_out), px(my - r_out), px(mx + r_out), px(my + r_out)), fill="white")
        draw.ellipse((px(mx - r_in), px(my - r_in), px(mx + r_in), px(my + r_in)), fill=CIRCLE_LINE_COLOR)
        draw_text(draw, (px(text_xy[0]), px(text_xy[1])), fmt_pct(proportionDict[anc]), f_pct, anchor=anchor)


def draw_center(canvas, person, fonts, center_text):
    """Grey human figure with the caption under it, centred in the donut hole."""
    draw = ImageDraw.Draw(canvas)
    cx, cy = DONUT_CENTER
    ph = person.height / R
    top = cy - (ph + CENTER_GAP + len(center_text) * CENTER_LINE_H) / 2
    canvas.paste(PERSON_COLOR, (int(round(px(cx) - person.width / 2)), ipx(top)), person)
    f = circle_font(fonts, CENTER_FONT)
    for i, line in enumerate(center_text):
        y = top + ph + CENTER_GAP + (i + 0.5) * CENTER_LINE_H
        draw_text(draw, (px(cx), px(y)), line, f, anchor="mm", fill=(45, 45, 45))


def circle_table_columns(fonts, texts, ancestryOrder):
    """Column widths (reference px), wide enough for the longest texts."""
    draw = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    f_head = circle_font(fonts, HEADER_FONT, bold=True)
    f_name = circle_font(fonts, NAME_FONT)
    f_pct = circle_font(fonts, PCT_FONT, bold=True)
    w = lambda text, f: text_width(draw, text, f) / R
    header = texts["circle_header"]
    name_x = TABLE_PAD + SWATCH_D + 12
    c1 = max(name_x + max(w(texts["names"][a], f_name) for a in ancestryOrder) + 16,
             w(header[0], f_head) + 28)
    c2 = max(w(header[1], f_head) + 28, w(fmt_pct(1), f_pct) + 28)
    c3 = max(BAR_COL_W, w(header[2], f_head) + 28)
    return c1, c2, c3


def circle_table(canvas, proportionDict, tiles, fonts, cols, texts, ancestryOrder):
    """Table: circle swatch + name | percentage | proportional patterned bar, plus total row."""
    c1, c2, c3 = cols
    tw = c1 + c2 + c3
    n = len(ancestryOrder)
    th = TABLE_HEADER_H + (n + 1) * TABLE_ROW_H
    x0, y0 = TABLE_X0, (CANVAS_H - th) / 2

    table = Image.new("RGB", (ipx(tw), ipx(th)), "white")
    d = ImageDraw.Draw(table)
    f_head = circle_font(fonts, HEADER_FONT, bold=True)
    f_name = circle_font(fonts, NAME_FONT)
    f_pct = circle_font(fonts, PCT_FONT, bold=True)
    f_total = circle_font(fonts, TOTAL_FONT, bold=True)

    total_top = TABLE_HEADER_H + n * TABLE_ROW_H
    d.rectangle((0, 0, table.width, ipx(TABLE_HEADER_H)), fill=HEADER_BG)
    d.rectangle((0, ipx(total_top), table.width, table.height), fill=TOTAL_BG)

    edges = (0, c1, c1 + c2, tw)
    for i, text in enumerate(texts["circle_header"]):
        draw_text(d, (px((edges[i] + edges[i + 1]) / 2), px(TABLE_HEADER_H / 2)), text, f_head,
                  anchor="mm", spacing=ipx(3))

    bar_max = c3 - 2 * BAR_PAD
    bar_ref = 1.0 if BAR_SCALE == "total" else (max(proportionDict[a] for a in ancestryOrder) or 1.0)
    for i, anc in enumerate(ancestryOrder):
        prop = proportionDict[anc]
        mid = TABLE_HEADER_H + (i + 0.5) * TABLE_ROW_H

        sw = ipx(SWATCH_D)
        circle = Image.new("L", (sw, sw), 0)
        ImageDraw.Draw(circle).ellipse((0, 0, sw - 1, sw - 1), fill=255)
        fill_shape(table, circle, (ipx(TABLE_PAD), int(round(px(mid) - sw / 2))), tile=tiles[anc])

        draw_text(d, (px(TABLE_PAD + SWATCH_D + 12), px(mid)), texts["names"][anc], f_name)
        draw_text(d, (px(c1 + c2 / 2), px(mid)), fmt_pct(prop), f_pct, anchor="mm")

        if is_shown(prop):                                   # no bar for values shown as 0.0%
            bw = max(BAR_MIN_W, bar_max * min(prop / bar_ref, 1.0))
            bar = Image.new("L", (ipx(bw), ipx(BAR_H)), 255)
            fill_shape(table, bar, (ipx(c1 + c2 + BAR_PAD), ipx(mid - BAR_H / 2)), tile=tiles[anc])

    total = sum(proportionDict[a] for a in ancestryOrder)
    mid = total_top + TABLE_ROW_H / 2
    draw_text(d, (px(c1 / 2), px(mid)), texts["total"], f_total, anchor="mm")
    draw_text(d, (px(c1 + c2 / 2), px(mid)), fmt_pct(total), f_pct, anchor="mm")
    bar = Image.new("L", (ipx(bar_max), ipx(BAR_H)), 255)
    fill_shape(table, bar, (ipx(c1 + c2 + BAR_PAD), ipx(mid - BAR_H / 2)), color=TOTAL_BAR_COLOR)

    # Grid lines
    line_w = max(1, ipx(1))
    for k in range(n + 1):
        y = px(TABLE_HEADER_H + k * TABLE_ROW_H)
        d.line((0, y, table.width, y), fill=GRID_COLOR, width=line_w)
    for x in (c1, c1 + c2):
        d.line((px(x), 0, px(x), table.height), fill=GRID_COLOR, width=line_w)

    # Paste with rounded corners and draw the border
    corners = Image.new("L", table.size, 0)
    ImageDraw.Draw(corners).rounded_rectangle((0, 0, table.width - 1, table.height - 1),
                                              radius=ipx(TABLE_RADIUS), fill=255)
    canvas.paste(table, (ipx(x0), ipx(y0)), corners)
    ImageDraw.Draw(canvas).rounded_rectangle(
        (ipx(x0), ipx(y0), ipx(x0) + table.width - 1, ipx(y0) + table.height - 1),
        radius=ipx(TABLE_RADIUS), outline=TABLE_BORDER, width=line_w)


def render_circle(proportionDict, tiles, person, fonts, cols, texts, ancestryOrder):
    """Donut + callouts + centre figure + table, shrunk from drawing scale to OUTPUT_SCALE."""
    width = TABLE_X0 + sum(cols) + MARGIN
    canvas = Image.new("RGB", (ipx(width), ipx(CANVAS_H)), "white")
    wedges = draw_donut(canvas, proportionDict, tiles, ancestryOrder)
    circle_callouts(canvas, proportionDict, wedges, fonts, ancestryOrder)
    draw_center(canvas, person, fonts, texts["circle_center"])
    circle_table(canvas, proportionDict, tiles, fonts, cols, texts, ancestryOrder)
    return canvas.resize((round(width * OUTPUT_SCALE), round(CANVAS_H * OUTPUT_SCALE)), Image.LANCZOS)

def main():
    args = parse_args()

    for label, path in (("Dataset", args.dataset), ("Image", args.image), ("Font", args.font)):
        if not path.exists():
            raise FileNotFoundError(f"{label} not found: {path}")

    output_root = resolve_output_dir(args.output_dir)
    output_root.mkdir(parents=True, exist_ok=True)

    # Everything that is the same for every participant
    fill_dirs = {"color": args.colors, "blackandwhite": args.patterns}
    tiles = {mode: load_tiles(fill_dirs[mode]) for mode in args.color_modes}

    # Pixel width of each figure: printed width at the defautl DPI (300)
    target_px = args.width_cm / 2.54 * args.dpi

    if "table" in args.plot_types:
        # figure resized so the layout comes out target_px wide after supersampling
        mask = figure_mask(args.image)
        layout_w = table_layout_width(args.font, mask.width / mask.height, args.languages)
        sil_h = round(REF_SIL_H * target_px / layout_w * TABLE_SUPERSAMPLE)
        sil_ref = load_figure(args.image, sil_h)
        sil_arr = np.array(sil_ref)
        sil_outline = figure_outline(sil_ref)
        S_draw = sil_h / REF_SIL_H
        table_tiles = {mode: {anc: scale_tile(t, PATTERN_TILE_SCALE * S_draw) for anc, t in tiles[mode].items()}
                       for mode in args.color_modes}
        sil_fills = {mode: figure_fills(sil_ref, table_tiles[mode], TABLE_ORDER) for mode in args.color_modes}

    if "circle" in args.plot_types:
        fonts = (args.font, args.font_bold or find_bold(args.font))
        # Widest language decides the scale, so every circle figure is at most target_px wide
        widest = max(TABLE_X0 + sum(circle_table_columns(fonts, TEXTS[lang], CIRCLE_ORDER)) + MARGIN
                     for lang in args.languages)
        set_circle_scale(target_px / widest)
        person = load_person(args.image)
        donut_tiles = {mode: circle_tiles(tiles[mode]) for mode in args.color_modes}
        cols = {lang: circle_table_columns(fonts, TEXTS[lang], CIRCLE_ORDER) for lang in args.languages}

    # One set of figures per participant
    n_samples = n_images = 0
    for row in read_samples(args.dataset):
        id_ = row["IID"]
        report_ = row["OTHER_ID"]
        proportionDict = {anc: float(row[anc]) for anc in ANCESTRIES}
        sample_dir = output_root / row["ANC"] / id_

        for mode in args.color_modes:
            if "table" in args.plot_types: 
                sil_img, bands = paint_figure(sil_arr, proportionDict, sil_fills[mode], sil_outline, TABLE_ORDER)

            for lang in args.languages:
                texts = TEXTS[lang]
                out_dir = sample_dir / lang
                out_dir.mkdir(parents=True, exist_ok=True)

                for plottype in args.plot_types:
                    if plottype == "table":
                        img = render_table(proportionDict, sil_img, bands, table_tiles[mode],
                                           args.font, texts, TABLE_ORDER, layout_w)
                    else:
                        img = render_circle(proportionDict, donut_tiles[mode], person, fonts,
                                            cols[lang], texts, CIRCLE_ORDER)
                    img.save(out_dir / f"{report_}_{plottype}_{mode}.png", dpi=(args.dpi, args.dpi))
                    n_images += 1

        n_samples += 1
        print(f"{id_}: done")

    print(f"{n_images} images for {n_samples} participants saved in {output_root}")

if __name__ == "__main__":
    main()
