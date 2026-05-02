import os
import json
import argparse
from pathlib import Path
from tqdm import tqdm
from PIL import Image
from datetime import datetime
import sys

# Support des fichiers HEIC/HEIF
from pillow_heif import register_heif_opener
register_heif_opener()

# Ajouter le backend au sys.path pour les imports absolus
base_dir = Path(__file__).resolve().parent.parent
sys.path.append(str(base_dir))

from app.model import embed_image
from app.retrieval import add_embeddings

def create_augmentations(img: Image.Image) -> dict[str, Image.Image]:
    """Applique les augmentations (rotations et scales) et retourne un dictionnaire {suffix: image}."""
    rotations = [-30, -20, -10, 0, 10, 20, 30]
    scales = [1.0, 1.5, 2.0]
    results = {}
    
    orig_w, orig_h = img.size
    for angle in rotations:
        rotated = img.rotate(-angle, expand=False, fillcolor='black')
        for scale in scales:
            new_w = int(orig_w / scale)
            new_h = int(orig_h / scale)
            
            left = (orig_w - new_w) / 2
            top = (orig_h - new_h) / 2
            right = (orig_w + new_w) / 2
            bottom = (orig_h + new_h) / 2
            
            cropped = rotated.crop((left, top, right, bottom))
            scaled = cropped.resize((orig_w, orig_h), Image.Resampling.LANCZOS)
            
            suffix = f"r{angle}_s{scale}"
            results[suffix] = scaled
            
    return results

def create_patches(img: Image.Image) -> dict[str, Image.Image]:
    """Découpe l'image en 9 patchs (grille 3x3)."""
    results = {}
    width, height = img.size
    patch_w = width // 3
    patch_h = height // 3
    
    for i in range(3):
        for j in range(3):
            left = i * patch_w
            top = j * patch_h
            right = left + patch_w
            bottom = top + patch_h
            
            patch = img.crop((left, top, right, bottom))
            suffix = f"p{i}{j}"
            results[suffix] = patch
            
    return results

def ingest_data(data_src: Path, do_augmentation: bool, do_patch: bool, save_output_dir: str):
    """
    Traite toutes les images d'un dossier source et les indexe dans ChromaDB.
    """
    if not data_src.exists():
        print(f"Erreur : le dossier source '{data_src}' n'existe pas.")
        return
        
    monuments_json_path = base_dir / "monuments.json"
    with open(monuments_json_path, "r", encoding="utf-8") as f:
        monuments_data = json.load(f)
        
    save_dir = None
    if save_output_dir is not None:
        if save_output_dir == "DEFAULT":
            timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
            save_dir = base_dir / "data" / "augmented" / timestamp_str
        else:
            save_dir = Path(save_output_dir)
            
        (save_dir / "format").mkdir(parents=True, exist_ok=True)
        if do_augmentation:
            (save_dir / "augmente").mkdir(parents=True, exist_ok=True)
        if do_patch:
            (save_dir / "patche").mkdir(parents=True, exist_ok=True)
        print(f"Sauvegarde des images activée dans : {save_dir}")
        
    batch_size = 100
    current_ids = []
    current_embeddings = []
    current_metadatas = []
    
    total_added = 0
    
    for monument_dir in data_src.iterdir():
        if not monument_dir.is_dir():
            continue
            
        monument_id = monument_dir.name
        # On lit les infos GPS pour la DB
        monument_info = monuments_data.get(monument_id, {})
        lat = monument_info.get("gps", {}).get("lat", 0.0)
        lng = monument_info.get("gps", {}).get("lng", 0.0)
        
        print(f"Traitement du monument : {monument_id}")
        
        images_to_process = []
        for img_path in monument_dir.iterdir():
            if img_path.suffix.lower() not in ['.jpg', '.jpeg', '.png', '.heic', '.heif']:
                continue
            images_to_process.append(img_path)
            
        for img_path in tqdm(images_to_process, desc=f"Images de {monument_id}"):
            try:
                with Image.open(img_path) as original_img:
                    original_img = original_img.convert("RGB")
                    
                    if save_dir:
                        original_img.save(save_dir / "format" / f"{monument_id}_{img_path.stem}.jpg", "JPEG", quality=95)
                    
                    # 1. Obtenir les variations selon l'augmentation
                    if do_augmentation:
                        variations = create_augmentations(original_img)
                        if save_dir:
                            for v_suff, v_img in variations.items():
                                v_img.save(save_dir / "augmente" / f"{monument_id}_{img_path.stem}_{v_suff}.jpg", "JPEG", quality=95)
                    else:
                        variations = {"orig": original_img}
                        
                    # 2. Obtenir les patchs sur les variations si demandé
                    final_images = {}
                    if do_patch:
                        for var_suffix, var_img in variations.items():
                            patches = create_patches(var_img)
                            for patch_suffix, patch_img in patches.items():
                                final_suffix = f"{var_suffix}_{patch_suffix}"
                                final_images[final_suffix] = patch_img
                                if save_dir:
                                    patch_img.save(save_dir / "patche" / f"{monument_id}_{img_path.stem}_{final_suffix}.jpg", "JPEG", quality=95)
                    else:
                        final_images = variations
                        
                    # 3. Indexation de chaque image finale
                    for final_suffix, final_img in final_images.items():
                        embedding = embed_image(final_img)
                        
                        doc_id = f"{monument_id}/{img_path.stem}_{final_suffix}.jpg"
                        
                        current_ids.append(doc_id)
                        current_embeddings.append(embedding.tolist())
                        current_metadatas.append({
                            "monument_id": monument_id,
                            "lat": lat,
                            "lng": lng
                        })
                        
                        if len(current_ids) >= batch_size:
                            add_embeddings(current_ids, current_embeddings, current_metadatas)
                            total_added += len(current_ids)
                            current_ids = []
                            current_embeddings = []
                            current_metadatas = []
                            
            except Exception as e:
                print(f"Erreur lors du traitement de {img_path}: {e}")
                
    # Ajout du dernier batch
    if current_ids:
        add_embeddings(current_ids, current_embeddings, current_metadatas)
        total_added += len(current_ids)
        
    print(f"\nIngestion terminée. {total_added} documents traités.")

def main():
    parser = argparse.ArgumentParser(description="Ingère des images dans ChromaDB avec formatage et augmentations optionnelles.")
    parser.add_argument("data_src", type=str, help="Chemin vers le dossier source (contenant les sous-dossiers par monument)")
    parser.add_argument("--augmentation", action="store_true", help="Génère des augmentations (rotation/échelle)")
    parser.add_argument("--patch", action="store_true", help="Découpe les images en patchs de 3x3")
    parser.add_argument("--save-output-dir", nargs="?", const="DEFAULT", default=None, help="Sauvegarde les images intermédiaires sur le disque. Par défaut dans data/augmented/<timestamp>")
    
    args = parser.parse_args()
    
    ingest_data(Path(args.data_src), args.augmentation, args.patch, args.save_output_dir)

if __name__ == "__main__":
    main()
