import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent))

from app.retrieval import get_collection

collection = get_collection()
print(f"Nombre total d'images indexées : {collection.count()}")

if collection.count() > 0:
    peek = collection.peek(1)
    print("\nExemple de document stocké :")
    print("- ID :", peek["ids"][0])
    print("- Métadonnées :", peek["metadatas"][0])
    print("- Taille de l'embedding :", len(peek["embeddings"][0]))