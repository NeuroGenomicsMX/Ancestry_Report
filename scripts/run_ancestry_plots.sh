#!/bin/bash
#SBATCH --job-name=ancestry_plot
#SBATCH --output=logs/%x_%j.out
#SBATCH --error=logs/%x_%j.err
#SBATCH --time=06:00:00
#SBATCH --cpus-per-task=4
#SBATCH --mem=8G

set -euo pipefail

echo "Job $SLURM_JOB_ID starting on $(hostname) at $(date)"

# ---- Environment ----
module purge
module load python38/3.8.3

python3.8 -c "import PIL" 2>/dev/null || {
    echo "ERROR: Pillow not available in this environment."
    echo "       Install it with: pip install --user Pillow"
    exit 1
}

# --- Default values ---
DATASET=""
IMAGE=""
FONT=""
OUTPUT_DIR=""

# --- Parseo de argumentos nombrados ---
while [[ $# -gt 0 ]]; do
    case "$1" in
        --dataset)
            DATASET="$2"
            shift 2
            ;;
        --image)
            IMAGE="$2"
            shift 2
            ;;
        --font)
            FONT="$2"
            shift 2
            ;;
        --output-dir)
            OUTPUT_DIR="$2"
            shift 2
            ;;
        *)
            echo "Argumento desconocido: $1"
            exit 1
            ;;
    esac
done

if [ -z "$DATASET" ]; then
    echo "Error: debes especificar --dataset"
    exit 1
fi

# --- Construir el comando ---
CMD="python3.8 scripts/ancestry_plot.py --dataset \"$DATASET\""
[ -n "$IMAGE" ] && CMD="$CMD --image \"$IMAGE\""
[ -n "$FONT" ] && CMD="$CMD --font \"$FONT\""
[ -n "$OUTPUT_DIR" ] && CMD="$CMD --output-dir \"$OUTPUT_DIR\""

echo "Running: $CMD"
eval $CMD

echo "Job $SLURM_JOB_ID finished at $(date)"
