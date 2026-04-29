import os
import shutil
from pathlib import Path
from PIL import Image
from collections import Counter

def main():
    """Ce script copie les images depuis `data_lyon/` vers `data/raw/` en les convertissant au format JPEG.
    Les étapes sont :
    1. Parcours des sous-dossiers de `data_lyon/` (un par monument)
    2. Pour chaque image, ouverture avec PIL et conversion en RGB si nécessaire
    3. Sauvegarde au format JPEG dans `data/raw/{monument_id}/`
    4. Affichage d'un résumé à la fin (nombre d'images copiées, formats rencontrés)
    """
    base_dir = Path(__file__).resolve().parent.parent
    src_dir = base_dir / "data_lyon"
    dst_dir = base_dir / "data" / "raw"

    if not src_dir.exists():
        print(f"Source directory not found: {src_dir}")
        return

    dst_dir.mkdir(parents=True, exist_ok=True)
    
    copied = 0
    formats_counter = Counter()

    for monument_dir in src_dir.iterdir():
        if not monument_dir.is_dir():
            continue
            
        monument_id = monument_dir.name
        out_monument_dir = dst_dir / monument_id
        out_monument_dir.mkdir(parents=True, exist_ok=True)

        for img_path in monument_dir.iterdir():
            if not img_path.is_file():
                continue
                
            try:
                with Image.open(img_path) as img:
                    formats_counter[img.format] += 1
                    
                    dst_path = out_monument_dir / f"{img_path.stem}.jpg"
                    if dst_path.exists():
                        continue
                        
                    if img.mode != "RGB":
                        img = img.convert("RGB")
                    
                    img.save(dst_path, "JPEG", quality=95) 
                    copied += 1
            except Exception as e:
                print(f"Failed to process {img_path}: {e}")

    print(f"Copied and converted {copied} images.")
    print("Formats encountered:", dict(formats_counter))

if __name__ == "__main__":
    main()
