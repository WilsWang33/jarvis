"""
Train YOLOv8n on the Dota Auto Chess hero dataset,
then export to OpenVINO IR format for Intel Arc GPU inference.

Usage:
    .venv/Scripts/python.exe scripts/train.py
    .venv/Scripts/python.exe scripts/train.py --epochs 150 --imgsz 640
"""

import argparse
import shutil
from pathlib import Path

DATA_YAML = Path(__file__).parent.parent / "dataset" / "data.yaml"
MODELS_DIR = Path(__file__).parent.parent / "models"
OUTPUT_PT = MODELS_DIR / "hero_yolo.pt"
OUTPUT_OV = MODELS_DIR / "hero_yolo_openvino"


def count_images(split: str) -> int:
    p = Path(__file__).parent.parent / "dataset" / "images" / split
    return len(list(p.glob("*.jpg"))) + len(list(p.glob("*.png")))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--device", type=str, default="cpu",
                        help="'cpu' for Intel Arc via OpenVINO, '0' for CUDA GPU")
    parser.add_argument("--export-only", action="store_true",
                        help="Skip training, only export existing hero_yolo.pt to OpenVINO")
    args = parser.parse_args()

    from ultralytics import YOLO

    if not args.export_only:
        train_count = count_images("train")
        val_count = count_images("val")
        print(f"[Train] Dataset: {train_count} train / {val_count} val images")
        if train_count < 10:
            print("[Train] WARNING: Very few training images. Collect at least 20 per class.")

        print(f"[Train] Starting YOLOv8n training for {args.epochs} epochs...")
        model = YOLO("yolov8n.pt")
        results = model.train(
            data=str(DATA_YAML),
            epochs=args.epochs,
            imgsz=args.imgsz,
            batch=args.batch,
            device=args.device,
            project=str(MODELS_DIR / "runs"),
            name="hero_detect",
            exist_ok=True,
            # Data augmentation suited for game screenshots
            hsv_h=0.01,    # Minimal hue shift (game colors are consistent)
            hsv_s=0.3,
            hsv_v=0.3,
            flipud=0.0,    # Don't flip vertically (UI is fixed orientation)
            fliplr=0.3,
            mosaic=0.8,
            scale=0.5,
        )

        best_pt = MODELS_DIR / "runs" / "hero_detect" / "weights" / "best.pt"
        if best_pt.exists():
            shutil.copy(best_pt, OUTPUT_PT)
            print(f"[Train] Best weights saved to {OUTPUT_PT}")
        else:
            print(f"[Train] Could not find best.pt at {best_pt}")
            return
    else:
        print("[Export] Skipping training, loading existing weights...")

    # Export to OpenVINO IR format for Intel Arc
    if not OUTPUT_PT.exists():
        print(f"[Export] ERROR: {OUTPUT_PT} not found. Run training first.")
        return

    print("[Export] Exporting to OpenVINO IR format...")
    model = YOLO(str(OUTPUT_PT))
    model.export(
        format="openvino",
        imgsz=args.imgsz,
        half=False,           # INT8/FP16 quantization requires calibration data
        dynamic=False,
    )

    # ultralytics exports to <model_name>_openvino_model/ next to the .pt file
    exported_dir = OUTPUT_PT.parent / "hero_yolo_openvino_model"
    if exported_dir.exists():
        if OUTPUT_OV.exists():
            shutil.rmtree(OUTPUT_OV)
        shutil.move(str(exported_dir), str(OUTPUT_OV))
        print(f"[Export] OpenVINO model saved to {OUTPUT_OV}")
    else:
        print(f"[Export] WARNING: Could not find exported directory at {exported_dir}")
        print("[Export] Check the ultralytics export output above for the actual path.")

    print("\n[Done] Ready to run main.py")


if __name__ == "__main__":
    main()
