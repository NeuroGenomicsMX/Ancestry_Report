#!/bin/bash
/opt/python/3.11.3/bin/python -c "import PIL" 2>/dev/null || {
    echo "ERROR: Pillow not available in this environment."
    echo "       Install it with: pip install --user Pillow"
    exit 1
}

# --- Default values ---
DATASET=""
IMAGE=""
FONT=""
OUTPUT_DIR=""
JOBS=8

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
        --jobs)
            JOBS="$2"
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
[ -z "$OUTPUT_DIR" ] && OUTPUT_DIR="Outputs/run_$(date +%Y%m%d_%H%M%S)"
OUTPUT_DIR=$(realpath -m "$OUTPUT_DIR")
mkdir -p "$OUTPUT_DIR"

# --- Split dataset into $JOBS ---
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
head -n 1 "$DATASET" > "$TMP/header"
tail -n +2 "$DATASET" | grep -v '^[[:space:]]*$' > "$TMP/body"
TOTAL=$(wc -l < "$TMP/body")
split -n l/"$JOBS" -d -a 3 "$TMP/body" "$TMP/part_"

# --- Launch one copy script ---
PIDS=()
for part in "$TMP"/part_*; do
    [ -s "$part" ] || continue
    cat "$TMP/header" "$part" > "$part.tsv"
    CMD=(/opt/python/3.11.3/bin/python scripts/ancestry_plots.py --dataset "$part.tsv" --output-dir "$OUTPUT_DIR"  --width-cm 25 --dpi 300)
    [ -n "$IMAGE" ] && CMD+=(--image "$IMAGE")
    [ -n "$FONT" ]  && CMD+=(--font "$FONT")
    "${CMD[@]}" > "$part.log" 2>&1 &
    PIDS+=($!)
done

echo "Running ${#PIDS[@]} parallel copies on $TOTAL samples -> $OUTPUT_DIR"

# --- Wait for all background processes to finish ---
for pid in "${PIDS[@]}"; do
    wait "$pid"
done

# --- Collect results and show errors from any copy that failed ---
FAILED=0
for i in "${!PIDS[@]}"; do
    if ! wait "${PIDS[$i]}"; then
        FAILED=$((FAILED + 1))
        echo "ERROR in copy $i:"; tail -n 5 "$(ls "$TMP"/part_*.log | sed -n "$((i+1))p")"
    fi
done

DONE=$(find "$OUTPUT_DIR" -name '*.png' | wc -l)
START=$(date +%s)
fmt() { printf '%02d:%02d:%02d' $(($1/3600)) $(($1%3600/60)) $(($1%60)); }
echo "Done: $DONE/$TOTAL plots in $(fmt $(( $(date +%s) - START ))) | $FAILED failed copies"
[ "$FAILED" -eq 0 ]