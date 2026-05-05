import os
import sys
import json
import argparse
import random
from pathlib import Path
from datetime import datetime, timezone
from tqdm import tqdm
from PIL import Image

# Support des fichiers HEIC/HEIF
from pillow_heif import register_heif_opener
register_heif_opener()

# Ajouter le backend au sys.path pour les imports absolus
base_dir = Path(__file__).resolve().parent.parent
sys.path.append(str(base_dir))

from app.model import embed_image
from app.retrieval import add_embeddings, reset_db, search, search_detailed
from data_pipeline.ingest_data import create_augmentations, create_patches

def evaluate(data_src: Path, proportion: int, do_augmentation: bool, do_patch: bool, filter_gps: bool, detailed_eval: bool = False, top_k: int = 1, patch_test: bool = False, augmentation_test: bool = False, save_output_dir: str = None):
    """
    Exécute le processus d'évaluation du modèle de reconnaissance.
    """
    if not data_src.exists():
        print(f"Erreur : le dossier source '{data_src}' n'existe pas.")
        return
        
    eval_dir = base_dir / "evaluation"
    eval_dir.mkdir(parents=True, exist_ok=True)
    
    monuments_json_path = base_dir / "monuments.json"
    with open(monuments_json_path, "r", encoding="utf-8") as f:
        monuments_data = json.load(f)
        
    print("--- 1. Réinitialisation de la base vectorielle ---")
    reset_db()
    
    save_dir = None
    if save_output_dir is not None:
        if save_output_dir == "DEFAULT":
            timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
            save_dir = base_dir / "data" / "augmented" / timestamp_str
        else:
            save_dir = Path(save_output_dir)
            
        for category in ["database", "tests"]:
            (save_dir / category / "format").mkdir(parents=True, exist_ok=True)
            (save_dir / category / "augmented").mkdir(parents=True, exist_ok=True)
            (save_dir / category / "patch").mkdir(parents=True, exist_ok=True)
        print(f"Sauvegarde des images activée dans : {save_dir}")
    
    print("\n--- 2. Préparation et Ingestion des données ---")
    
    test_images = [] # Liste de tuples: (path, monument_id, lat, lng)
    
    batch_size = 100
    current_ids = []
    current_embeddings = []
    current_metadatas = []
    total_added = 0
    
    for monument_dir in data_src.iterdir():
        if not monument_dir.is_dir():
            continue
            
        monument_id = monument_dir.name
        monument_info = monuments_data.get(monument_id, {})
        lat = monument_info.get("gps", {}).get("lat", 0.0)
        lng = monument_info.get("gps", {}).get("lng", 0.0)
        
        all_images = []
        for img_path in monument_dir.iterdir():
            if img_path.suffix.lower() in ['.jpg', '.jpeg', '.png', '.heic', '.heif']:
                all_images.append(img_path)
                
        random.shuffle(all_images)
        nb_train = int(len(all_images) * (proportion / 100.0))
        
        # Fallback : au moins 1 image en base, et au moins 1 image en test (si possible)
        if len(all_images) > 1:
            if nb_train == 0:
                nb_train = 1
            elif nb_train == len(all_images):
                nb_train = len(all_images) - 1
        else:
            nb_train = 1 # Si 1 seule image, elle va dans la base vectorielle
            
        train_list = all_images[:nb_train]
        test_list = all_images[nb_train:]
        
        for img_path in test_list:
            test_images.append((img_path, monument_id, lat, lng))
            
        for img_path in tqdm(train_list, desc=f"Ingestion de {monument_id}"):
            try:
                with Image.open(img_path) as original_img:
                    original_img = original_img.convert("RGB")
                    
                    if save_dir:
                        original_img.save(save_dir / "database" / "format" / f"{monument_id}_{img_path.stem}.jpg", "JPEG", quality=95)
                        
                    if do_augmentation:
                        variations = create_augmentations(original_img)
                        if save_dir:
                            for v_suff, v_img in variations.items():
                                v_img.save(save_dir / "database" / "augmented" / f"{monument_id}_{img_path.stem}_{v_suff}.jpg", "JPEG", quality=95)
                    else:
                        variations = {"orig": original_img}
                        
                    final_images = {}
                    if do_patch:
                        for var_suffix, var_img in variations.items():
                            patches = create_patches(var_img)
                            for patch_suffix, patch_img in patches.items():
                                final_suffix = f"{var_suffix}_{patch_suffix}"
                                final_images[final_suffix] = patch_img
                                if save_dir:
                                    patch_img.save(save_dir / "database" / "patch" / f"{monument_id}_{img_path.stem}_{final_suffix}.jpg", "JPEG", quality=95)
                    else:
                        final_images = variations
                        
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
                print(f"Erreur lors de l'ingestion de {img_path}: {e}")
                
    if current_ids:
        add_embeddings(current_ids, current_embeddings, current_metadatas)
        total_added += len(current_ids)
        
    print(f"\nIngestion terminée. {total_added} documents traités pour l'entraînement.")
    
    print("\n--- 3. Évaluation sur la base de test ---")
    
    results = []
    correct_total = 0
    total_test = 0
    correct_per_monument = {}
    total_per_monument = {}
    sum_distance_correct = 0.0
    
    # Variables pour --detailed-eval
    sum_first_correct_score = 0.0
    count_first_correct = 0
    sum_first_incorrect_score = 0.0
    count_first_incorrect = 0
    
    for img_path, true_monument_id, lat, lng in tqdm(test_images, desc="Test des images"):
        try:
            with Image.open(img_path) as original_img:
                original_img = original_img.convert("RGB")
                
                if save_dir:
                    if augmentation_test or patch_test:
                        original_img.save(save_dir / "tests" / "format" / f"{true_monument_id}_{img_path.stem}.jpg", "JPEG", quality=95)
                        
                if augmentation_test:
                    variations = create_augmentations(original_img)
                    if save_dir and patch_test:
                        for v_suff, v_img in variations.items():
                            v_img.save(save_dir / "tests" / "augmented" / f"{true_monument_id}_{img_path.stem}_{v_suff}.jpg", "JPEG", quality=95)
                else:
                    variations = {"orig": original_img}
                    
                final_images = {}
                if patch_test:
                    for var_suffix, var_img in variations.items():
                        patches = create_patches(var_img)
                        for patch_suffix, patch_img in patches.items():
                            final_suffix = f"{var_suffix}_{patch_suffix}"
                            final_images[final_suffix] = patch_img
                else:
                    final_images = variations
                    
                for final_suffix, test_img in final_images.items():
                    total_test += 1
                    embedding = embed_image(test_img)
                    
                    true_label = monuments_data.get(true_monument_id, {}).get("nom", true_monument_id)
                    test_name_full = f"{img_path.name}_{final_suffix}"
                    
                    if detailed_eval:
                        res_list = search_detailed(embedding, lat, lng, top_k=top_k, filter_bool=filter_gps)
                        
                        first_correct_score = None
                        first_incorrect_score = None
                        
                        for r in res_list:
                            if r["monument_id"] == true_monument_id:
                                if first_correct_score is None:
                                    first_correct_score = r["score"]
                            else:
                                if first_incorrect_score is None:
                                    first_incorrect_score = r["score"]
                                    
                        pred_id = res_list[0]["monument_id"] if res_list else None
                        score = res_list[0]["score"] if res_list else 0.0
                        distance = (1.0 - score) * 2.0
                        
                        results.append({
                            "test_image": test_name_full,
                            "true_monument": {
                                "id": true_monument_id,
                                "label": true_label
                            },
                            "recognized_monuments": res_list
                        })
                        
                        if first_correct_score is not None:
                            sum_first_correct_score += first_correct_score
                            count_first_correct += 1
                            
                        if first_incorrect_score is not None:
                            sum_first_incorrect_score += first_incorrect_score
                            count_first_incorrect += 1
                    else:
                        # Pour l'évaluation, si on filtre par GPS, on utilise les vraies coordonnées du monument
                        # Cela simule le fait que l'utilisateur est devant le monument
                        res = search(embedding, lat, lng, top_k=1, filter_bool=filter_gps)
                        
                        pred_id = res.get("monument_id")
                        score = res.get("score", 0.0)
                        # Retrouver la distance à partir du score : score = 1.0 - (distance / 2.0)
                        distance = (1.0 - score) * 2.0 
                        
                        results.append({
                            "test_image": test_name_full,
                            "true_monument": {
                                "id": true_monument_id,
                                "label": true_label
                            },
                            "recognized_monument": {
                                "id": pred_id,
                                "score": score
                            }
                        })
                    
                    total_per_monument[true_monument_id] = total_per_monument.get(true_monument_id, 0) + 1
                    
                    success = (pred_id == true_monument_id)
                    
                    if success:
                        correct_total += 1
                        correct_per_monument[true_monument_id] = correct_per_monument.get(true_monument_id, 0) + 1
                        sum_distance_correct += distance
                        
                    if save_dir:
                        prefix = "" if success else "X_"
                        if patch_test:
                            target_subfolder = "patch"
                        elif augmentation_test:
                            target_subfolder = "augmented"
                        else:
                            target_subfolder = "format"
                        test_img.save(save_dir / "tests" / target_subfolder / f"{prefix}{true_monument_id}_{img_path.stem}_{final_suffix}.jpg", "JPEG", quality=95)
                        
        except Exception as e:
            print(f"Erreur lors du test de {img_path}: {e}")
            
    timestamp_str = datetime.now().strftime("%m%d_%H%M%S")
    results_dir = eval_dir / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    result_filename = results_dir / f"result_{timestamp_str}.json"
    
    with open(result_filename, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
        
    print(f"\n--- 4. Bilan de l'évaluation ---")
    print(f"Résultats détaillés sauvegardés dans : {result_filename}")
    
    if total_test > 0:
        accuracy = (correct_total / total_test) * 100
    else:
        accuracy = 0.0
        
    avg_distance = sum_distance_correct / correct_total if correct_total > 0 else 0.0
    
    bilan_lines = []
    bilan_lines.append(f"Date de l'évaluation : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    bilan_lines.append(f"Paramètres : proportion={proportion}%, augmentation={do_augmentation}, patch={do_patch}, filter_gps={filter_gps}, detailed_eval={detailed_eval}, top_k={top_k}, patch_test={patch_test}, augmentation_test={augmentation_test}, save_output_dir={save_output_dir}")
    bilan_lines.append(f"Reconnaissances correctes totales : {correct_total} / {total_test} ({accuracy:.2f}%)")
    bilan_lines.append(f"Score moyen de distance (bons résultats) : {avg_distance:.4f}")
    
    if detailed_eval:
        avg_first_correct = sum_first_correct_score / count_first_correct if count_first_correct > 0 else 0.0
        avg_first_incorrect = sum_first_incorrect_score / count_first_incorrect if count_first_incorrect > 0 else 0.0
        bilan_lines.append(f"Score moyen du 1er correct récupéré : {avg_first_correct:.4f}")
        bilan_lines.append(f"Score moyen du 1er incorrect (distinct) récupéré : {avg_first_incorrect:.4f}")
    bilan_lines.append("Reconnaissances correctes par monument :")
    for m_id, t_count in total_per_monument.items():
        c_count = correct_per_monument.get(m_id, 0)
        acc = (c_count / t_count) * 100 if t_count > 0 else 0.0
        bilan_lines.append(f"  - {m_id} : {c_count} / {t_count} ({acc:.2f}%)")
        
    bilan_text = "\n".join(bilan_lines)
    print("\n" + bilan_text)
    
    logs_filename = eval_dir / "logs.txt"
    with open(logs_filename, "a", encoding="utf-8") as f:
        f.write("\n" + "="*50 + "\n")
        f.write(bilan_text)
        
def main():
    parser = argparse.ArgumentParser(description="Évaluation du modèle sur un dataset d'images.")
    parser.add_argument("data_src", type=str, help="Chemin vers le dossier source (avec sous-dossiers par monument).")
    parser.add_argument("--proportion", type=int, default=80, help="Pourcentage d'images pour la base vectorielle (défaut: 80).")
    parser.add_argument("--augmentation", action="store_true", help="Active l'augmentation pour l'ingestion (défaut: false).")
    parser.add_argument("--patch", action="store_true", help="Active le découpage en patchs pour l'ingestion (défaut: false).")
    parser.add_argument("--filter-gps", action="store_true", help="Active le filtrage GPS lors du test (défaut: false).")
    parser.add_argument("--detailed-eval", action="store_true", help="Active l'évaluation détaillée avec récupération des top_k résultats (défaut: false).")
    parser.add_argument("--top_k", type=int, default=1, help="Nombre de résultats à récupérer si detailed-eval est activé (défaut: 1).")
    parser.add_argument("--patch_test", action="store_true", help="Active le découpage en patchs pour le test (défaut: false).")
    parser.add_argument("--augmentation_test", action="store_true", help="Active l'augmentation pour le test (défaut: false).")
    parser.add_argument("--save-output-dir", nargs="?", const="DEFAULT", default=None, help="Sauvegarde les images générées pendant l'évaluation.")
    
    args = parser.parse_args()
    
    evaluate(
        Path(args.data_src),
        args.proportion,
        args.augmentation,
        args.patch,
        args.filter_gps,
        args.detailed_eval,
        args.top_k,
        args.patch_test,
        args.augmentation_test,
        args.save_output_dir
    )

if __name__ == "__main__":
    main()