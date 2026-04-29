import os
import json
import argparse
from pathlib import Path
from tqdm import tqdm
from PIL import Image
import sys

# Ajouter le backend au sys.path pour les imports absolus
base_dir = Path(__file__).resolve().parent.parent
sys.path.append(str(base_dir))

from app.model import embed_image
from app.retrieval import get_collection
import chromadb

def build_index():
    """Ce script construit l'index de ChromaDB à partir des images augmentées.
    Les étapes sont :
    1. Suppression de l'index existant (si présent) et création d'une nouvelle collection
    1. Parcours des sous-dossiers de `data/augmented/` (un par monument)
    2. Pour chaque image, génération d'un embedding
    3. Ajout des embeddings à la collection ChromaDB
    4. Affichage d'un résumé à la fin (nombre d'images embeddées)
    """
    db_path = base_dir / "embeddings"
    augmented_dir = base_dir / "data" / "augmented"
    monuments_json = base_dir / "monuments.json"
    
    if not augmented_dir.exists():
        print(f"Augmented data directory not found: {augmented_dir}")
        return
        
    with open(monuments_json, "r") as f:
        monuments_data = json.load(f)
        
    # Recréer la collection
    client = chromadb.PersistentClient(path=str(db_path))
    try:
        client.delete_collection("monuments")
    except Exception:
        pass
        
    collection = client.create_collection(
        name="monuments",
        metadata={"hnsw:space": "cosine"}
    )

    #ToDo : éventuellement faire une variante complétant la base existante (via get_or_create_collection)
    
    # Parcours des images augmentées et construction de la liste d'images pour la génération des embeddings
    images_to_embed = []
    for monument_dir in augmented_dir.iterdir():
        if not monument_dir.is_dir():
            continue
        for img_path in monument_dir.iterdir():
            if img_path.suffix.lower() in ['.jpg', '.jpeg']:
                images_to_embed.append((monument_dir.name, img_path))
                
    batch_size = 100
    current_ids = []
    current_embeddings = []
    current_metadatas = []
    
    print(f"Embedding {len(images_to_embed)} images...")

    # Génération des embeddings et ajout à la collection par batch (de batch_size = 100)
    for monument_id, img_path in tqdm(images_to_embed):
        try:
            with Image.open(img_path) as img:
                img = img.convert("RGB")
                embedding = embed_image(img)
            
            # Récupération des coordonnées GPS depuis monuments.json pour enrichir les métadonnées
            monument = monuments_data.get(monument_id, {})
            lat = monument.get("gps", {}).get("lat", 0.0)
            lng = monument.get("gps", {}).get("lng", 0.0)
            
            doc_id = f"{monument_id}/{img_path.name}"
            
            # Todo: éventuellement ajouter un timestamp (dans les métadatas))
            current_ids.append(doc_id)
            current_embeddings.append(embedding.tolist())
            current_metadatas.append({
                "monument_id": monument_id,
                "lat": lat,
                "lng": lng
            })
            
            # Ajouter par batch pour éviter de surcharger la mémoire
            if len(current_ids) >= batch_size:
                collection.add(
                    ids=current_ids,
                    embeddings=current_embeddings,
                    metadatas=current_metadatas
                )
                current_ids = []
                current_embeddings = []
                current_metadatas = []
                
        except Exception as e:
            print(f"Failed to embed {img_path}: {e}")
            
    # Add remaining
    if current_ids:
        collection.add(
            ids=current_ids,
            embeddings=current_embeddings,
            metadatas=current_metadatas
        )

    print("Index built successfully.")

if __name__ == "__main__":
    build_index()
