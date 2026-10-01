# Ancestry Report

This report generates ancestry profiles for patients and controls within the LARGE-PD study. This initiative serves to acknowledge their invaluable contribution to advancing Parkinson's disease research.

Before proceeding with the code execution, please consider the following crucial information:

*   **Computational Requirements**: This process can be computationally intensive, potentially requiring several hours and significant processing power. We recommend utilizing a high-performance computing cluster if available.
*   **Input Data**: You will need pre-generated ancestry information for your participants, preferably in TSV format.
*   **Resource Availability**: All necessary resources, apart from your specific data, are included within this GitHub repository.
*   **Support**: For any questions or assistance, please contact us at: medina.alexiel@gmail.com, rubimarch201@gmail.com, yuliana.sogo2006@gmail.com

## Usage

Follow this general pipeline to generate your final output. This process is divided into two distinct scripts:

1.  Thoroughly read this `README.md` file.
2.  Download all required resources and establish the recommended project structure.
3.  Install all necessary dependencies.
4.  Place your data files into the `data/` directory. See the 'Input TSV format' section for details.
5.  Execute the first script to generate ancestry plot PNG images. See the 'Generating Ancestry Plots' section.
6.  Utilize the plots generated in the previous step to run the second script, which will produce the final PDF reports. See the 'Generating final PDF reports' section.
7.  Verify the correct generation of your final reports. Contact us via email for any concerns or issues.

## Project Structure

To ensure proper functionality and organization, we strongly recommend downloading all project data from this GitHub repository and adopting the following directory structure:

```
Ancestry_Report/
├── scripts/                                                # Directory for scripts (Python and Bash)
│   ├── ancestry_plot.py                                      # Script 1 - Creates plots
│   ├── run_ancestry_plots.sh                                 # SLURM/sbatch launcher for Script 1
│   └── create-pdfs-cluster.py                                # Script 2 - Merges plots into PDFs
├── resources/                                              # Directory for essential resources
│   ├── person.png                                            # Default reference silhouette [Script 1]
│   ├── Arial.TTF                                             # Default reference font [Script 1]
│   ├── Clean_March26_ReporteAscendencia_LARGE-PD-1.pdf       # Cover page template [Script 2]
│   └── Clean_March26_ReporteAscendencia_LARGE-PD-2.pdf       # Results page template [Script 2]
├── data/                                                   # Directory for participant TSV files
│   └── your_dataset.tsv                                      # Place YOUR dataset here
├── Outputs/                                                # Directory for generated results
├── logs/                                                   # SLURM execution logs
├── requirements.txt                                        # Project dependencies
└── README.md                                               # This documentation
```

*   **Initialization**: Create all directories and add their corresponding files.
*   **`scripts/`**: Files within this directory should remain unmodified, though you are encouraged to review their functionality.
*   **`resources/`**: This directory contains default files crucial for the workflow. While these can be modified, note that visual results may be less accurate as the code was optimized for the default settings.
*   **`data/`**: This directory is where you must place your participant TSV files. This is the only file type you need to provide yourself.
*   **`Outputs/`**: This directory will store all generated plots and PDF files.
*   **`logs/`**: This directory will contain all code outputs and error messages. Review these logs to identify any issues encountered during execution and report them as needed.

## Installation

To ensure consistent execution with the intended environment, run the following commands in your terminal. Confirm that the `requirements.txt` file is present in your working directory.

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Input TSV format

Your TSV file should be space-separated and contain at least the following columns:

```
IID  POP  ANC  EUR  EAS  NAT  AFR  SAS
```
-   `IID`: Sample identifier
-   `POP`: Should be 'ALL'
-   `ANC`: Research group for data allocation (used to organize output subfolders by researcher)
-   `EUR`, `EAS`, `NAT`, `AFR`, `SAS`: Admixture proportions (0–1) for each ancestry

## Generating Ancestry Plots

This section utilizes the `ancestry_plot.py` script. For cluster execution with Slurm, use `run_ancestry_plots.sh`.

This script generates per-sample ancestry admixture plots. Each plot features a reference silhouette visually represented by horizontal bands, with each band's proportion corresponding to the admixture percentage of a specific ancestry. A text panel displaying percentages and the sample ID is also included.

### Arguments

| Argument          | Required | Default                            | Description                                                                                                    |
|:------------------|:--------:|------------------------------------|----------------------------------------------------------------------------------------------------------------|
| `--dataset`       | Yes      | —                                  | Path to the participants TSV. Expected columns: `IID`, `POP`, `ANC`, `EUR`, `EAS`, `NAT`, `AFR`, `SAS`         |
| `--image`         | No       | `resources/person.png`             | Reference silhouette image for coloring                                                                        |
| `--font`          | No       | `resources/Arial.TTF`              | TrueType font used in the text panel                                                                           |
| `--output-dir`    | No       | `Outputs/run_<timestamp>_<job_id>` | Directory for saving results. If not specified, a unique name is automatically generated to prevent overwriting. |

### Examples of usage

1.  Navigate to the main project directory (`Ancestry_Report/`).
2.  Execute the 'Basic run' command, replacing `your_data.tsv` with the actual filename of your TSV data.
3.  Optionally, customize the reference image, font, and/or output directory as desired.

```bash
# Basic run with auto-generated output folder name
sbatch scripts/run_ancestry_plots.sh --dataset data/your_data.tsv

# Specifying a custom output directory
sbatch scripts/run_ancestry_plots.sh --dataset data/your_data.tsv --output-dir Outputs/results_batch1

# Using a different silhouette and font
sbatch scripts/run_ancestry_plots.sh \
    --dataset data/data.tsv \
    --image resources/other_image.png \
    --font resources/other_font.ttf \
    --output-dir Outputs/results_batch1
```

### Output

The default output will be a timestamped directory to prevent overwriting previous runs. Inside this directory, you will find further subdirectories, each organized by research group, containing the respective images for their participants.

```
Outputs/run_<timestamp>/
├── <ANC_1>/
│   ├── <IID_1>.png
│   └── <IID_2>.png
├── <ANC_2>/
    └── ...
```

# Generating final PDF reports
Once `ancestry_plot.py` has generated the per-sample PNG images, use `create-pdfs-cluster.py` to insert each image into the report PDF template, producing one final PDF per participant.

## What you need before starting
1. The PNG images already generated by `ancestry_plot.py.` (see the previous section).
2. The two PDF templates (cover page and results page), already included in `resources/`, you don't need to create them:
- `Clean_March26_ReporteAscendencia_LARGE-PD-1.pdf`
- `Clean_March26_ReporteAscendencia_LARGE-PD-2.pdf`
- Dependencies installed (see the Installation section above — you only need to do this once).


### Arguments

| Argument              | Required | Default  | Description                                                                               |
| :-------------------- | :------: | -------- | ----------------------------------------------------------------------------------------- |
| `--outputs-dir`       |    Yes   | —        | Folder containing the PNG images from `ancestry_plot.py`, grouped by population subfolder |
| `--pdfs-dir`          |    Yes    | —       | Folder where the generated PDFs will be saved                                             |
| `--page1`             |    Yes   | —       | Path to the cover page PDF template                                                       |
| `--page2`             |    Yes   | —       | Path to the results page PDF template.                                                    |
| `--x`, `--y`          |    No    | 360, 287 | Position where the ancestry image is placed on the page.                                  |
| `--width`, `--height` |    No    | 190,200  | Size of the inserted image.                                                               |
| `--limit`             |    No    | —       | Process only the first N images (useful for testing).                                     |

### Before you run the command

You'll need to open a terminal and navigate to the project folder. If you're new to this:

1. Open your terminal application (on Mac: Terminal app; on the cluster:
   connect via SSH as usual).
2. Use the `cd` command to move into the project folder, for example:
```bash
   cd path/to/Ancestry_Report
```
3. Confirm you're in the right place by running `pwd` — it should print
   a path ending in `Ancestry_Report`.

### Not sure where your PNG images are?

If you ran `ancestry_plot.py` without specifying `--output-dir`, it created a folder automatically named something like `Outputs/run_20260930_143022/`. Check inside your `Outputs/` folder for the most recently created subfolder — that's the one to use as `--outputs-dir`.

### Examples of usage

Navigate to the main project directory (`Ancestry_Report/`) and run:

```bash
python scripts/create-pdfs-cluster.py \
    --outputs-dir Outputs/results_batch1 \
    --pdfs-dir PDFs_Finales/results_batch1 \
    --page1 resources/Clean_March26_ReporteAscendencia_LARGE-PD-1.pdf \
    --page2 resources/Clean_March26_ReporteAscendencia_LARGE-PD-2.pdf
```


Here's what each part of the command does:
- `python scripts/create-pdfs-cluster.py` → runs the script
- `--outputs-dir Outputs/results_batch1` → tells it where your PNG images are
- `--pdfs-dir PDFs_Finales/results_batch1` → tells it where to save the PDFs
- `--page1` / `--page2` → the report templates (leave these as shown, they
  point to files already included in the repo)

**Important:** `--outputs-dir` and `--pdfs-dir` depend entirely on where you saved your own files. Do not copy the example paths above as-is — replace them with your actual folder names. If you're not sure what to put there, check where `ancestry_plot.py` saved its output in the previous step.

**A note on processing time:** this depends on how many participants you have — expect a few seconds per participant. For large datasets, consider using `--limit` first to test with just a few images.

### How do I know it worked?

While it runs, you'll see messages printed on screen like:

```
Found 45 images in Outputs/batch1
Generated: PDFs_Finales/batch1/AR/UM12345.pdf
Generated: PDFs_Finales/batch1/AR/UM12346.pdf
...
Done.
```
When you see `Done`. at the end, the process is complete. Go to the folder you specified in `--pdfs-dir`, your final PDFs will be there, organized into subfolders by population group.

# Output

```
PDFs_Finales/<ANC>/<IID>.pdf
```

One PDF per participant, combining the cover page and the results page with their personalized ancestry plot inserted.

# Troubleshooting
| Error                                  | Likely cause                                                                           |
| -------------------------------------- | -------------------------------------------------------------------------------------- |
| `FileNotFoundError`                    | One of the paths you typed is misspelled, or that file/folder doesn't actually exist. Double-check you copied the path correctly. |
| No output printed, process seems stuck | It may be processing a large number of images — this can take a while, just wait.                                      |
| `PdfReadError`                         | 	One of your template PDFs (`--page1` or `--page2`) may be corrupted or not a valid PDF file.                               |

If you run into an error you can't solve, contact us at the emails listed at the top of this README.
