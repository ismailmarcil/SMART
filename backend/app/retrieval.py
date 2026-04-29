import chromadb
from pathlib import Path
import numpy as np

_COLLECTION_INSTANCE = None

def get_collection() -> chromadb.Collection:
    global _COLLECTION_INSTANCE
    if _COLLECTION_INSTANCE is None:
        base_dir = Path(__file__).resolve().parent.parent
        db_path = base_dir / "embeddings"
        db_path.mkdir(parents=True, exist_ok=True)
        
        client = chromadb.PersistentClient(path=str(db_path))
        _COLLECTION_INSTANCE = client.get_or_create_collection(
            name="monuments",
            metadata={"hnsw:space": "cosine"}
        )
    return _COLLECTION_INSTANCE

def search(embedding: np.ndarray, top_k: int = 1) -> dict:
    #ToDo : éventuellement récupérer que la collection centrée sur les coordonnées GPS
    # - traitement éventuellement fait en amont au démarrage de l'application par user
    collection = get_collection()
    
    if collection.count() == 0:
        raise RuntimeError("ChromaDB collection is empty. Please run build_index.py first.")
        
    results = collection.query(
        query_embeddings=[embedding.tolist()],
        n_results=top_k
    )
    
    if not results['ids'] or not results['ids'][0]:
        return {"monument_id": None, "score": 0.0}
        
    monument_id = results['metadatas'][0][0]['monument_id']
    distance = results['distances'][0][0]
    score = 1.0 - (distance / 2.0)
    
    return {"monument_id": monument_id, "score": score}
