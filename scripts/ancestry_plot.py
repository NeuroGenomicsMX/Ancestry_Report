"""Generate per-sample ancestry admixture plots.

For each sample row in the TSV of participants (space separated), this script:
  1. Colors a reference silhouette image in
     horizontal bands, one band per ancestry, sized proportionally to that
     ancestry's admixture percentage (changeLeavesColor).
  2. Builds a text panel listing each ancestry's percentage and the sample
     ID (build_panel).
  3. Combines panel + colored silhouette side by side, scales the result
     down by 20%, and saves it.

Output: Outputs/<ANC>/<IID>.png, one PNG per input row,
grouped into a subfolder per research group (ANC column).

Expected columns in TSV: IID, POP; ANC, EUR, EAS, NAT, AFR, SAS

Requires Pillow (PIL) and a TrueType font available
"""

import csv
import os
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
from datetime import datetime
import argparse

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RESOURCES_ROOT = PROJECT_ROOT / "resources"

def parse_args():
    parser = argparse.ArgumentParser(description = "Generate per-sample ancestry admixture plots")
    parser.add_argument("--dataset", type = Path, required = True,
                        help = "TSV dataset of participants separated by space. Columns: IID, POP, ANC, EUR, EAS, NAT, AFR, SAS")
    parser.add_argument("--image", type = Path, default = RESOURCES_ROOT / "person.png",
                        help = "Silhoutte image to design plot. Default: resources/person.png")
    parser.add_argument("--font", type = Path, default=RESOURCES_ROOT / "Arial.TTF", 
                        help = "Font for plot. Default: resources/Arial.TTF")
    parser.add_argument("--output-dir", type = Path, default = None,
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

def changeLeavesColor(refName, proportionDict, colorDict, ancestryOrder):
    """Recolor a silhouette image in ancestry-proportional horizontal bands.

    Scans the reference image top to bottom in ancestry_order, painting a
    band of `height * proportion` rows solid with that ancestry's color.
    Pixels that are already transparent in the reference (alpha == 0, i.e.
    outside the silhouette) stay transparent, so the output keeps the same
    shape as the reference image but filled like a stacked bar chart.

    Args:
        refName: path to the source PNG (a silhouette / "person" image).
        proportionDict: ancestry code -> fraction of image height (0-1).
        colorDict: ancestry code -> "#RRGGBB" hex color string.
        ancestryOrder: Order in which ancestries will be shown

    Returns:
        A new RGBA PIL.Image with each band colored per its ancestry.
    """

    # Save picture
    pictureRef = Image.open(refName).convert("RGBA")
    # Save width and height of picture
    width, height = pictureRef.size

    # Creates new image with new mode and size
    pictureNew = Image.new(mode="RGBA", size=(width, height))

    baseline = 0

    # For every ancestry, 
    for anc in ancestryOrder:

        # Saves proportions from one specific ancestry
        proportion = proportionDict[anc]
        # Identifies number of rows that represent that ancestry
        numRow = int(height * proportion)  # rounds down; leftover rows if proportions don't sum to exactly 1

        # Gets hexadecimal color depending of ancestry pre-defined color, takes off #
        hexCode = colorDict[anc].lstrip("#")
        # Converts Hexadecimal Code into Red, Green and Blue integer components
        R, G, B = tuple(int(hexCode[i:i+2], 16) for i in (0,2,4))

        # For every column in the width
        for col in range(width):
            # For every line from the baseline until the number of row it should be
            for line in range(baseline, baseline + numRow):

                # Reads the color of the image in that specific pixel
                color = pictureRef.getpixel((col, line))

                # If the pixel is transparent, it paints it with a white pixel 
                if color[3] == 0:
                    pictureNew.putpixel((col,line),(255,255,255,0))
                # If the pixel is not transparent, it paints it with the correspondent color
                else:
                    pictureNew.putpixel((col,line),(R,G,B,255))

        # Updated the baseline with the final row that we finished painting.
        baseline += numRow

    # Returns the picture fully painted with all the ancestries
    return pictureNew


def build_panel(proportionDict, colorDict, height, font_chosen, id_, ancestryOrder):
    """Build a text panel listing ancestry percentages and the sample ID.

    Args:
        proportionDict: ancestry code -> fraction of admixture (0-1).
        colorDict: ancestry code -> "#RRGGBB" hex color, used as that
            ancestry's text color so it matches the silhouette band.
        height: panel height in pixels; pass the silhouette image's height
            so the panel lines up with it once the two are combined.
        id_: sample identifier, printed at the bottom of the panel.
        ancestryOrder: Order in which ancestries will be shown

    Returns:
        An RGBA PIL.Image, (height * 0.4) wide, with one line per ancestry
        that has proportion > 0, plus "ID: <id_>" at the bottom.
    """
    # Creates width based on image height
    panel_width = int(height * 0.4)

    # Creates image in RGBA format, with the accorded measures and white
    panel = Image.new("RGBA", (panel_width, height), (255,255,255,255))
    draw = ImageDraw.Draw(panel)

    # Asign fonts por image
    font = ImageFont.truetype(font_chosen, 35)
    font_small = ImageFont.truetype(font_chosen, 18)

    y = 40
    spacing = 50

    # For every ancestry in the list
    for anc in ancestryOrder:
        # Get the proportion
        prop = proportionDict[anc]

        # If proportion is 0, saltartela
        if prop <= 0:
            continue

        # Get percentage and round with 1 decimal
        percent = round(prop * 100, 1)
        # Create text
        text = f"{anc} {percent}%"

        # Draw the text with the correspondent color and font
        draw.text((30, y), text, fill=colorDict[anc], font=font)

        # Update y axis space
        y += spacing

    # draw ID at the bottom
    draw.text((30, height - 40), f"ID: {id_}", fill="black", font=font_small)

    # Return image of panel
    return panel

def main():
    args = parse_args()

    if not args.dataset.exists():
        raise FileNotFoundError(f"Dataset not found: {args.dataset}")
    if not args.image.exists():
        raise FileNotFoundError(f"Image not found: {args.image}")
    if not args.font.exists():
        raise FileNotFoundError(f"Font not found: {args.font}")

    dataAncestry = args.dataset
    refImage = args.image
    refArial = args.font
    OUTPUT_ROOT = resolve_output_dir(args.output_dir)
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)

    ancestry_order = ["AFR","EAS","EUR","NAT","SAS"]
    colorDict = {
        "NAT": "#008B45",
        "EUR": "#EE2C2C",
        "AFR": "#1874CD",
        "SAS": "#E066FF",
        "EAS": "#FFD39B"
    }

    # --- Main pipeline: read one row per sample, build and save its plot ---
    with open(dataAncestry) as f:

        # Saves TEST.txt in reader, separated by tab
        reader = csv.DictReader(f, delimiter=" ")

        # For each row (participant) in the document
        for row in reader:
            # ---- Save data from the participant ------
            # Saves ID and batch of participant
            id_ = row["IID"]

            # Registers each proportion of participant
            proportionDict = {
                "EUR": float(row["EUR"]),
                "NAT": float(row["NAT"]),
                "AFR": float(row["AFR"]),
                "EAS": float(row["EAS"]),
                "SAS": float(row["SAS"])
            }

            # ----- Create folder based on ANC -----
            anc = row["ANC"]
            output_dir = OUTPUT_ROOT / anc
            os.makedirs(output_dir, exist_ok=True)
            
            # ----- Generate ancestry plot ------
            # generate ancestry plot
            plot_img = changeLeavesColor(refImage, proportionDict, colorDict, ancestry_order)

            # generate left text panel
            panel_img = build_panel(proportionDict, colorDict, plot_img.height, refArial, id_, ancestry_order)

            # combine both images
            gap = 20
            combined_width = panel_img.width + plot_img.width + gap
            height = plot_img.height

            combined = Image.new("RGBA", (combined_width, height), (255,255,255,255))
            combined.paste(panel_img, (0,0))
            combined.paste(plot_img, (panel_img.width + gap,0))
            
            scale = 0.8
            new_width = int(combined.width * scale)
            new_height = int(combined.height * scale)

            filename = f"{id_}.png"
            output_path = os.path.join(output_dir, filename)
            
            combined = combined.resize((new_width, new_height), Image.LANCZOS)
            combined.save(output_path)

if __name__ == "__main__":
    main()
