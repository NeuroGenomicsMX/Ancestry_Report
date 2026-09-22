# Ancestry Report

Generates per-sample ancestry admixture plots: a reference silhouette
colored in horizontal bands proportional to each ancestry's admixture
percentage, combined with a text panel listing the percentages and the
sample ID.

## Project structure

```
Ancestry_Report/
├── scripts/
│   ├── ancestry_plot.py        # main script
│   └── run_ancestry_plots.sh         # SLURM/sbatch launcher
├── resources/
│   ├── person.png              # reference silhouette (default)
│   └── Arial.TTF                # reference font (default)
├── data/                        # participant TSVs (NOT pushed to git)
├── Outputs/                     # generated results (NOT pushed to git)
├── logs/                        # SLURM logs
├── requirements.txt
└── README.md
```

## Installation

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Usage

```bash
sbatch scripts/run_ancestry_plots.sh --dataset data/data.tsv 
```

### Arguments

| Argument          | Required | Default                            | Description |
|--------------------|:--------:|--------------------------------------|--------------|
| `--dataset`        | Yes      | —                                     | Path to the participants TSV. Expected columns: `IID`, `POP`, `ANC`, `EUR`, `EAS`, `NAT`, `AFR`, `SAS` |
| `--image`          | No       | `resources/person.png`               | Reference silhouette to color |
| `--font`           | No       | `resources/Arial.TTF`                | TrueType font used in the text panel |
| `--output-dir`     | No       | `Outputs/run_<timestamp>_<job_id>`   | Directory where results are saved. If not specified, a unique name is generated automatically so previous runs are never overwritten |

### Examples

```bash
# Basic run, output folder name auto-generated
sbatch scripts/run_ancestry_plots.sh --dataset data/data.tsv 

# Specifying a custom output directory
sbatch scripts/run_ancestry_plots.sh --dataset data/data.tsv --output-dir Outputs/results_batch1

# Using a different silhouette and font
sbatch scripts/run_ancestry_plots.sh \
    --dataset data/data.tsv \
    --image resources/other_image.png \
    --font resources/other_font.ttf \
    --output-dir Outputs/results1

```

## Input TSV format

File separated by spaces, with at least these columns:

```
IID  POP  ANC  EUR  EAS  NAT  AFR  SAS
```

- `IID`: sample identifier
- `POP`: should be 'ALL'
- `ANC`: Research group to send data (`ANC` is used to group the output subfolders by researcher)
- `EUR`, `EAS`, `NAT`, `AFR`, `SAS`: admixture proportions (0–1) for each ancestry

## Output

```
Outputs/run_<timestamp>/
├── <ANC_1>/
│   ├── <IID_1>.png
│   └── <IID_2>.png
├── <ANC_2>/
    └── ...
```

## Notes

- `data/` and `Outputs/` are excluded from version control (`.gitignore`)
  because they contain sensitive participant data.
- The Pillow version in `requirements.txt`, version changes can subtly
  alter the visual output.


## Generating final PDF reports

Once `ancestry_plot.py` has generated the per-sample PNG images, use
`create-pdfs-cluster.py` to insert each image into the report PDF template,
producing one final PDF per participant.

### Requirements

Same as above — make sure dependencies are installed:

```bash
pip install -r requirements.txt
```

You'll also need the two report template PDFs, already included in
`resources/`:
- `Clean_March26_ReporteAscendencia_LARGE-PD-1.pdf` (cover page)
- `Clean_March26_ReporteAscendencia_LARGE-PD-2.pdf` (results page)

### Usage

```bash
python scripts/create-pdfs-cluster.py \
    --outputs-dir PATH_TO_YOUR_PNG_IMAGES \
    --pdfs-dir PATH_WHERE_PDFS_WILL_BE_SAVED \
    --page1 resources/Clean_March26_ReporteAscendencia_LARGE-PD-1.pdf \
    --page2 resources/Clean_March26_ReporteAscendencia_LARGE-PD-2.pdf
```

`--outputs-dir` and `--pdfs-dir` depend on where you saved your own
files — replace them with your actual paths.

### Arguments

| Argument | Required | Default | Description |
|---|:---:|---|---|
| `--outputs-dir` | Yes | — | Folder containing the PNG images from `ancestry_plot.py`, grouped by population subfolder |
| `--pdfs-dir` | Yes | — | Folder where the generated PDFs will be saved |
| `--page1` | Yes | — | Path to the cover page PDF template |
| `--page2` | Yes | — | Path to the results page PDF template (where the ancestry image is overlaid) |
| `--x`, `--y` | No | 360, 287 | Position where the image is placed on the page |
| `--width`, `--height` | No | 190, 200 | Size of the inserted image |
| `--limit` | No | — | Process only the first N images (useful for testing) |

### Output
`PDFs_Finales/<ANC>/<IID>.pdf`
 
One PDF per participant, combining the cover page and the results page
with their ancestry plot inserted.

### Common errors

| Error | Likely cause |
|---|---|
| `FileNotFoundError` | One of the paths is misspelled or the file/folder doesn't exist |
| No output printing, seems stuck | Large number of images, it's still processing, wait |
| `PdfReadError` | One of the template PDFs is corrupted or not a valid PDF |
