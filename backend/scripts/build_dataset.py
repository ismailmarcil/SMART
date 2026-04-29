import os
import argparse
from pathlib import Path
from PIL import Image
from pillow_heif import register_heif_opener

register_heif_opener()

def build_dataset(src: Path, dst: Path):
    """Ce script génère des images augmentées à partir des images brutes.
    Les étapes sont :
    1. Parcours des sous-dossiers de `data/raw/` (un par monument)
    2. Pour chaque image, application de transformations (rotation, mise à l'échelle)
    3. Sauvegarde des images augmentées dans `data/augmented/`
    4. Affichage d'un résumé à la fin (nombre d'images générées)
    """
    if not src.exists():
        print(f"Source directory not found: {src}")
        return
    
    dst.mkdir(parents=True, exist_ok=True)
    rotations = [-30, -20, -10, 0, 10, 20, 30]
    scales = [1.0, 1.5, 2.0]
    total_generated = 0
    
    for monument_dir in src.iterdir():
        if not monument_dir.is_dir():
            continue
            
        monument_id = monument_dir.name
        out_monument_dir = dst / monument_id
        out_monument_dir.mkdir(parents=True, exist_ok=True)
        
        for img_path in monument_dir.iterdir():
            if not img_path.is_file() or img_path.suffix.lower() not in ['.jpg', '.jpeg', '.png', '.heic', '.heif']:
                continue
                
            try:
                with Image.open(img_path) as img:
                    img = img.convert("RGB")
                    orig_w, orig_h = img.size
                    stem = img_path.stem
                    
                    for angle in rotations:
                        rotated = img.rotate(-angle, expand=False, fillcolor='black')
                        
                        for scale in scales:
                            # Zoom in
                            new_w = int(orig_w / scale)
                            new_h = int(orig_h / scale)
                            
                            left = (orig_w - new_w) / 2
                            top = (orig_h - new_h) / 2
                            right = (orig_w + new_w) / 2
                            bottom = (orig_h + new_h) / 2
                            
                            cropped = rotated.crop((left, top, right, bottom))
                            scaled = cropped.resize((orig_w, orig_h), Image.Resampling.LANCZOS)
                            
                            out_filename = f"{stem}_r{angle}_s{scale}.jpg"
                            scaled.save(out_monument_dir / out_filename, "JPEG", quality=95)
                            total_generated += 1
            except Exception as e:
                print(f"Failed to process {img_path}: {e}")
                
    print(f"Successfully generated {total_generated} augmented images.")

def main():
    """Point d'entrée du script de génération de dataset.
    Utilisation :
    python build_dataset.py --src data/raw --dst data/augmented
    Les arguments sont :
    --src : chemin vers le dossier contenant les images brutes (par défaut data/raw)
    --dst : chemin vers le dossier de destination pour les images augmentées (par défaut data/augmented)"""
    parser = argparse.ArgumentParser(description="Augment raw images for the dataset")
    base_dir = Path(__file__).resolve().parent.parent
    parser.add_argument("--src", type=str, default=str(base_dir / "data" / "raw"), help="Source directory containing raw images")
    parser.add_argument("--dst", type=str, default=str(base_dir / "data" / "augmented"), help="Destination directory for augmented images")
    args = parser.parse_args()
    
    build_dataset(Path(args.src), Path(args.dst))

if __name__ == "__main__":
    main()
