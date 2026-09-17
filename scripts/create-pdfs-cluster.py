import argparse
import os
from io import BytesIO
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from pypdf import PdfReader, PdfWriter


def build_overlay(img_path, x, y, w, h):
    buf = BytesIO()
    doc = canvas.Canvas(buf)
    doc.drawImage(ImageReader(img_path), x, y, w, h, mask='auto')
    doc.save()
    buf.seek(0)
    return PdfReader(buf).pages[0]


def main():
    parser = argparse.ArgumentParser(description="Fusiona overlays de ancestria en el reporte PDF")
    parser.add_argument("--outputs-dir", required=True)
    parser.add_argument("--pdfs-dir", required=True)
    parser.add_argument("--page1", required=True)
    parser.add_argument("--page2", required=True)
    parser.add_argument("--x", type=int, default=360)
    parser.add_argument("--y", type=int, default=287)
    parser.add_argument("--width", type=int, default=190)
    parser.add_argument("--height", type=int, default=200)
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    with open(args.page1, "rb") as f1:
        page1_bytes = BytesIO(f1.read())
    with open(args.page2, "rb") as f2:
        page2_bytes = BytesIO(f2.read())

    png_files = []
    for pop in os.listdir(args.outputs_dir):
        pop_dir = os.path.join(args.outputs_dir, pop)
        if os.path.isdir(pop_dir):
            for filename in os.listdir(pop_dir):
                if filename.endswith(".png"):
                    png_files.append((pop, filename))
    png_files.sort()
    print(f"Encontradas {len(png_files)} imagenes en {args.outputs_dir}")

    if args.limit is not None:
        png_files = png_files[:args.limit]
        print(f"Procesando solo las primeras {len(png_files)} (modo prueba)")

    for pop, filename in png_files:
        img_path = os.path.join(args.outputs_dir, pop, filename)
        id_stem = filename.replace(".png", "")

        overlay = build_overlay(img_path, args.x, args.y, args.width, args.height)

        page2 = PdfReader(page2_bytes).pages[0]
        page2.merge_page(overlay)

        page1 = PdfReader(page1_bytes).pages[0]

        writer = PdfWriter()
        writer.add_page(page1)
        writer.add_page(page2)

        output_dir = os.path.join(args.pdfs_dir, pop)
        os.makedirs(output_dir, exist_ok=True)
        output_path = os.path.join(output_dir, f"{id_stem}.pdf")

        with open(output_path, "wb") as out:
            writer.write(out)

        print(f"Generado: {output_path}")

    print("Listo.")


if __name__ == "__main__":
    main()
