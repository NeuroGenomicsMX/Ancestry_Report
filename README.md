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
- The Pillow version in `requirements.txt` — version changes can subtly
  alter the visual output.
