import chromadb
from pathlib import Path
import numpy as np
from haversine import haversine, Unit
from datetime import datetime, timezone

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


def search(embedding: np.ndarray, lat: float, lon: float, top_k: int = 1, filter_bool: bool = True) -> dict:
    #ToDo : éventuellement récupérer que la collection centrée sur les coordonnées GPS
    # - traitement éventuellement fait en amont au démarrage de l'application par user
    collection = get_collection()
    
    if collection.count() == 0:
        raise RuntimeError("ChromaDB collection is empty. Please run build_index.py first.")
        
    # Filtre GPS
    if filter_bool:
        nearby_ids = get_nearby_ids(collection, lat, lon)
        if not nearby_ids:
            return {"monument_id": None, "score": 0.0}

        results = collection.query(
            query_embeddings=[embedding.tolist()],
            where={"monument_id": {"$in": nearby_ids}},
            n_results=min(top_k, len(nearby_ids))
        )
    else:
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


def search_detailed(embedding: np.ndarray, lat: float, lon: float, top_k: int = 1, filter_bool: bool = True) -> list[dict]:
    """
    Fonction alternative à search qui renvoie les top_k résultats sous forme de liste.
    """
    collection = get_collection()
    
    if collection.count() == 0:
        raise RuntimeError("ChromaDB collection is empty. Please run build_index.py first.")
        
    # Filtre GPS
    if filter_bool:
        nearby_ids = get_nearby_ids(collection, lat, lon)
        if not nearby_ids:
            return []

        results = collection.query(
            query_embeddings=[embedding.tolist()],
            where={"monument_id": {"$in": nearby_ids}},
            n_results=top_k
        )
    else:
        results = collection.query(
            query_embeddings=[embedding.tolist()],
            n_results=top_k
        )

    # Création de la liste        
    if not results['ids'] or not results['ids'][0]:
        return []
        
    returned_list = []
    for i in range(len(results['ids'][0])):
        doc_id = results['ids'][0][i]
        meta = results['metadatas'][0][i]
        monument_id = meta['monument_id']
        dist = results['distances'][0][i]
        score = 1.0 - (dist / 2.0)
        
        returned_list.append({
            "image_id": doc_id,
            "monument_id": monument_id,
            "score": score
        })
        
    return returned_list


def add_embeddings(ids: list[str], embeddings: list[list[float]], metadatas: list[dict]):
    """
    Ajoute des embeddings à ChromaDB sans écraser les existants.
    Ajoute un timestamp dans les métadonnées.
    
    Paramètres:
    - ids: liste d'identifiants (str)
    - embeddings: liste de vecteurs (list[float])
    - metadatas: liste de dictionnaires de métadonnées
    """
    collection = get_collection()
    
    # Ajouter le timestamp s'il n'y est pas
    current_time = datetime.now(timezone.utc).isoformat()
    for meta in metadatas:
        if "timestamp" not in meta:
            meta["timestamp"] = current_time
            
    # Filtrons les existants pour éviter une erreur.
    existing = collection.get(ids=ids)
    existing_ids = set(existing["ids"])
    
    new_ids = []
    new_embeddings = []
    new_metadatas = []
    
    for i, doc_id in enumerate(ids):
        if doc_id not in existing_ids:
            new_ids.append(doc_id)
            new_embeddings.append(embeddings[i])
            new_metadatas.append(metadatas[i])
            
    if new_ids:
        collection.add(
            ids=new_ids,
            embeddings=new_embeddings,
            metadatas=new_metadatas
        )
        print(f"{len(new_ids)} embeddings ajoutés avec succès.")
    else:
        print("Aucun nouvel embedding à ajouter (tous existent déjà).")


def delete_embeddings(ids: list[str] = None, monuments: list[str] = None):
    """
    Supprime des documents de la base vectorielle.
    
    Paramètres:
    - ids: liste d'identifiants à supprimer.
    - monuments: liste de noms de monuments à supprimer.
    """
    collection = get_collection()
    
    if ids:
        collection.delete(ids=ids)
        print(f"Suppression des embeddings avec ids: {ids}")
        
    if monuments:
        # ChromaDB Where clause with $in
        collection.delete(where={"monument_id": {"$in": monuments}})
        print(f"Suppression des embeddings pour les monuments: {monuments}")


def reset_db():
    """
    Supprime complètement la collection 'monuments' et la recrée.
    """
    global _COLLECTION_INSTANCE
    
    base_dir = Path(__file__).resolve().parent.parent
    db_path = base_dir / "embeddings"
    client = chromadb.PersistentClient(path=str(db_path))
    
    try:
        client.delete_collection("monuments")
        print("Collection 'monuments' supprimée.")
    except Exception:
        print("La collection 'monuments' n'existait pas.")
        
    _COLLECTION_INSTANCE = client.get_or_create_collection(
        name="monuments",
        metadata={"hnsw:space": "cosine"}
    )
    print("Collection 'monuments' recréée et prête.")


def visualize_embeddings() -> list[dict]:
    """
    Récupère et retourne tous les documents de la collection (sans leurs vecteurs numériques).
    
    Retourne:
    - liste de dictionnaires contenant 'id' et 'metadata'
    """
    collection = get_collection()
    
    results = collection.get(include=["metadatas"])
    
    display_data = []
    if results and "ids" in results:
        for doc_id, meta in zip(results["ids"], results["metadatas"]):
            display_data.append({
                "id": doc_id,
                "metadata": meta
            })
        
    return display_data
