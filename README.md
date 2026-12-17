# Ancestry Report

This report generates ancestry profiles.

> [!IMPORTANT]
> This branch only creates the ancestry plot images (PNG). It does not build the final PDF reports.

Before proceeding with the code execution, please consider the following crucial information:

*   **Computational Requirements**: This process can be computationally intensive, potentially requiring several hours and significant processing power. We recommend utilizing a high-performance computing cluster if available.
*   **Input Data**: You will need pre-generated ancestry information for your participants, preferably in TSV format.
*   **Resource Availability**: All necessary resources, apart from your specific data, are included within this GitHub repository.
*   **Support**: For any questions or assistance, please contact us at: medina.alexiel@gmail.com, rubimarch201@gmail.com, yuliana.sogo2006@gmail.com

## Usage

Follow this general pipeline to generate your plots:

1.  Thoroughly read this `README.md` file.
2.  Download all required resources and establish the recommended project structure.
3.  Install all necessary dependencies.
4.  Place your data files into the `data/` directory. See the 'Input TSV format' section for details.
5.  Run the launcher script to generate the ancestry plot PNG images. See the 'Generating Ancestry Plots' section.
6.  Verify the correct generation of your plots. Contact us via email for any concerns or issues.

## Project Structure

To ensure proper functionality and organization, we strongly recommend downloading all project data from this GitHub repository and adopting the following directory structure:

```
Ancestry_Report/
├── scripts/                                                # Directory for scripts (Python and Bash)
│   ├── ancestry_plots.py                                     # Creates the plots
│   └── run_ancestry_plots.sh                                 # Launcher: runs ancestry_plots.py in parallel (bash)
├── resources/                                              # Directory for essential resources
│   ├── person.png                                            # Default reference silhouette
│   ├── Montserrat-Medium.TTF                                 # Default font
│   ├── Arial.TTF                                             # Alternative font (optional)
│   ├── color/                                                # Colour fills: AFR.png, EAS.png, EUR.png, NAT.png, SAS.png
│   └── patterns/                                             # Black-and-white pattern fills: AFR.png, EAS.png, EUR.png, NAT.png, SAS.png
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
*   **`Outputs/`**: This directory will store all generated plots.
*   **`logs/`**: This directory will contain all code outputs and error messages. Review these logs to identify any issues encountered during execution and report them as needed.

## Installation

To ensure consistent execution with the intended environment, run the following commands in your terminal. Confirm that the `requirements.txt` file is present in your working directory.

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

The scripts need Python 3 with Pillow (8.2 or newer) and NumPy.

**On the cluster:** the launcher `run_ancestry_plots.sh` does not use this virtual environment. It always runs the Python installed at `/opt/python/3.11.3/bin/python`, and stops with `ERROR: Pillow not available in this environment.` if Pillow is missing. Install the dependencies for that Python instead:

```bash
/opt/python/3.11.3/bin/python -m pip install --user -r requirements.txt
```
If Python is installed somewhere else on your cluster, change that path in `scripts/run_ancestry_plots.sh`. It appears twice: in the Pillow check at the top and in the command that runs `ancestry_plots.py`. This is the only change the scripts would need.

## Input TSV format

Your TSV file should be tab- or space-separated and contain at least the following columns (other columns will be ignored):
```
IID  OTHER_ID  ANC  EUR  EAS  NAT  AFR  SAS
```
-   `IID`: Sample identifier (used as the participant's output subfolder)
-   `OTHER_ID`: Second identifier for the participant, e.g. the report ID (used in the image file names)
-   `ANC`: Research group for data allocation (used to organize output subfolders by researcher)
-   `EUR`, `EAS`, `NAT`, `AFR`, `SAS`: Admixture proportions (0–1) for each ancestry. Every value must be a number; a missing value such as `NA` causes an error.

## Generating Ancestry Plots

This section utilizes the `ancestry_plots.py` script through its launcher, `run_ancestry_plots.sh`. The launcher splits your dataset into parts and runs one copy of `ancestry_plots.py` on each part at the same time. 

This script generates per-sample ancestry admixture plots, of two kinds. The **table** plot features a reference figure visually represented by horizontal bands, with each band's proportion corresponding to the admixture percentage of a specific ancestry, next to a table of the percentages and above a stacked bar. The **circle** plot shows the same percentages as a donut chart next to a table. Every plot is made in Spanish and Portuguese, and both in colour and in black-and-white patterns (for greyscale printing).

### Arguments

| Argument          | Required | Default                            | Description                                                                                                    |
|:------------------|:--------:|------------------------------------|----------------------------------------------------------------------------------------------------------------|
| `--dataset`       | Yes      | —                                  | Path to the participants TSV. Expected columns: `IID`, `OTHER_ID`, `ANC`, `EUR`, `EAS`, `NAT`, `AFR`, `SAS`    |
| `--image`         | No       | `resources/person.png`             | Reference silhouette image for coloring                                                                        |
| `--font`          | No       | `resources/Montserrat-Medium.TTF`  | TrueType font used for all text in the plots                                                                   |
| `--output-dir`    | No       | `Outputs/run_<timestamp>`          | Directory for saving results. If not specified, a unique name is automatically generated to prevent overwriting. |
| `--jobs`          | No       | `8`                                | Number of copies of the script run in parallel. Match it to the number of CPUs you request.                   |

The launcher always makes both plot types, both languages and both color modes, 25 cm wide at 300 dpi.

### Examples of usage

1.  Navigate to the main project directory (`Ancestry_Report/`).
2.  Execute the 'Basic run' command, replacing `your_data.tsv` with the actual filename of your TSV data.
3.  Optionally, customize the reference image, font, output directory and/or number of parallel processes as desired.

```bash
# Basic run with output directory
bash ./scripts/run_ancestry_plots.sh --dataset ./data/your_dataset.tsv --output-dir ./output_directiory
```

### Output
The default output will be a timestamped directory to prevent overwriting previous runs. Inside this directory, you will find further subdirectories, each organized by research group, containing the respective images for their participants.

```
Outputs/run_<timestamp>/
├── <ANC_1>/
│   ├── <IID_1>/
│   │   ├── ES/
│   │   │   ├── <OTHER_ID>_table_color.png
│   │   │   ├── <OTHER_ID>_table_blackandwhite.png
│   │   │   ├── <OTHER_ID>_circle_color.png
│   │   │   └── <OTHER_ID>_circle_blackandwhite.png
│   │   └── PT/
│   │       └── ... (the same four plots, in Portuguese)
│   └── <IID_2>/
│       └── ...
├── <ANC_2>/
    └── ...
```

Each participant gets 8 PNG image outputs. Each image is 25 cm wide at 300 dpi (about 2,950 pixels), and the resolution is stored in the file, so Word and print software place it at that size.

# Troubleshooting
| Error                                  | Likely cause                                                                           |
| -------------------------------------- | -------------------------------------------------------------------------------------- |
| `FileNotFoundError`                    | One of the paths you typed is misspelled, or that file/folder doesn't actually exist. Double-check you copied the path correctly. `Fill image not found` means an image is missing from `resources/color/` or `resources/patterns/`. |
| `ERROR: Pillow not available in this environment.` | Pillow is not installed for the Python the launcher uses. See the 'Installation' section. |
| `ModuleNotFoundError: No module named 'numpy'` | NumPy is not installed for that same Python. See the 'Installation' section. |
| `ValueError: Missing column(s) in ...` | Your TSV lacks one of the required columns (for example, an older file with `POP` but no `OTHER_ID`), or a column name is misspelled. |
| `ValueError: could not convert string to float` | A missing or non-numeric value (e.g. `NA`) in an ancestry column. The copy that hits it stops there, so the participants after it in the same part get no plots. Fix the row and run again. |
| No output printed, process seems stuck | It may be processing a large number of images — this can take a while, just wait.     |

If you run into an error you can't solve, contact us at the emails listed at the top of this README.