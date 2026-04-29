import chromadb
from pathlib import Path
import numpy as np
from haversine import haversine, Unit

_COLLECTION_INSTANCE = None
GPS_RADIUS_M = 500 #metres 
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


def get_nearby_ids(collection: chromadb.Collection, lat: float, lon: float) -> list[str]:

    all_docs = collection.get(include=["metadatas"])  # ids retournés automatiquement par ChromaDB
    nearby = []
    distances = []
    for doc_id, meta in zip(all_docs["ids"], all_docs["metadatas"]):
        doc_lat = meta.get("lat")
        doc_lon = meta.get("lng")
        if doc_lat is None or doc_lon is None:
            continue
        dist = haversine((lat, lon), (doc_lat, doc_lon), unit=Unit.METERS)
        if dist <= GPS_RADIUS_M:
            nearby.append(meta.get("monument_id"))  # monument_id de la métadonnée, pas le doc_id complet
            distances.append(dist)
    # Dédupliquer (plusieurs images par monument)
    nearby = list(dict.fromkeys(nearby))
    avg_dist = sum(distances) / len(distances) if distances else 0.0
    print(f"[GPS filter] {len(nearby)}/{len(all_docs['ids'])} monuments dans le rayon {GPS_RADIUS_M:.0f}m | distance moyenne : {avg_dist:.1f}m")
    return nearby


def search(embedding: np.ndarray, lat: float, lon: float, top_k: int = 1) -> dict:
    #ToDo : éventuellement récupérer que la collection centrée sur les coordonnées GPS
    # - traitement éventuellement fait en amont au démarrage de l'application par user
    collection = get_collection()
    
    if collection.count() == 0:
        raise RuntimeError("ChromaDB collection is empty. Please run build_index.py first.")
        
    # Filtre GPS
    nearby_ids = get_nearby_ids(collection, lat, lon)
    if not nearby_ids:
        return {"monument_id": None, "score": 0.0}


    results = collection.query(
        query_embeddings=[embedding.tolist()],
        where={"monument_id": {"$in": nearby_ids}},
        n_results=min(top_k, len(nearby_ids))
    )
    if not results['ids'] or not results['ids'][0]:
        return {"monument_id": None, "score": 0.0}
        
    monument_id = results['metadatas'][0][0]['monument_id']
    distance = results['distances'][0][0]
    score = 1.0 - (distance / 2.0)
    
    return {"monument_id": monument_id, "score": score}
