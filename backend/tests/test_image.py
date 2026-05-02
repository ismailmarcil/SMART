import sys
from pathlib import Path
from PIL import Image
import numpy as np

sys.path.append(str(Path(__file__).resolve().parent.parent))
from app.model import embed_image
from app.retrieval import get_collection

if len(sys.argv) < 2:
    print("Usage: python test_image.py <chemin_vers_image>")
    sys.exit(1)

image_path = sys.argv[1]

# 1. Image -> Embedding
image = Image.open(image_path).convert("RGB")
embedding = embed_image(image)

print(f"Dimensions de l'embedding calculé : {embedding.shape}")
print(f"Aperçu du vecteur (5 premières composantes) : {embedding[:5]}\n")

# 2. Requête ChromaDB détaillée (top 3)
collection = get_collection()
results = collection.query(
    query_embeddings=[embedding.tolist()],
    n_results=3
)

print("-" * 40)
print("TOP 3 DES RÉSULTATS CHROMADB")
print("-" * 40)

ids = results['ids'][0]
distances = results['distances'][0]
metadatas = results['metadatas'][0]

for i in range(len(ids)):
    doc_id = ids[i]             # ex: "opera_de_lyon/IMG_2024_r0_s1.0.jpg"
    distance = distances[i]     # Distance cosinus (entre 0 et 2)
    score = 1.0 - (distance / 2.0) # Similarité (entre 0 et 1)
    meta = metadatas[i]
    
    print(f"Résultat #{i+1}")
    print(f"  Monument projeté : {meta['monument_id']}")
    print(f"  Fichier dataset  : {doc_id}")
    print(f"  Distance brute   : {distance:.4f}")
    print(f"  Score similarité : {score:.4f} ({(score*100):.1f}%)\n")