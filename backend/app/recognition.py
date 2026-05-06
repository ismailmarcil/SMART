"""
app/recognition.py — Logique métier pour la reconnaissance.
"""

import base64
import io
import json
import os
import logging
from pathlib import Path
from PIL import Image
from fastapi import HTTPException

from app.model import embed_image
from app.retrieval import search, get_collection
from app.performance import PerformanceTracker

logger = logging.getLogger(__name__)

CONFIDENCE_THRESHOLD = float(os.getenv("CONFIDENCE_THRESHOLD", "0.83"))
MONUMENTS_PATH = Path(__file__).resolve().parent.parent / "monuments.json"

with open(MONUMENTS_PATH, encoding='utf-8') as f:
    MONUMENTS: dict = json.load(f)


def process_recognition(req, filter_gps: bool = True):
    """
    Exécute le traitement de reconnaissance d'image.
    
    Paramètres:
    - req: app.api.RecognizeRequest, la requête contenant l'image et le GPS
    - filter_gps: bool, active ou non le filtrage par GPS dans ChromaDB
    
    Retourne:
    - response: app.api.RecognizeResponse, la réponse formatée
    """
    from app.api import RecognizeResponse, MonumentGPS
    
    # Initialiser le tracker de performance
    collection = get_collection()
    db_size = collection.count()
    tracker = PerformanceTracker(gps_enabled=filter_gps, db_size=db_size)

    # Étape 1 : Décodage de l'image base64 → PIL Image
    try:
        with tracker.step("image_decode"):
            image_bytes = base64.b64decode(req.image)
            image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except Exception as e:
        logger.warning("Image non décodable : %s", e)
        raise HTTPException(
            status_code=422,
            detail={"error": "invalid_image", "detail": str(e)},
        )

    # Étape 2 : Extraction de l'embedding via DINOv2
    try:
        with tracker.step("embedding_total"):
            embedding = embed_image(image, tracker=tracker)
    except Exception as e:
        logger.error("Erreur lors de l'extraction de l'embedding: %s", e)
        raise HTTPException(status_code=500, detail="Error generating embedding")

    # Étape 3 : Recherche par similarité dans ChromaDB
    try:
        with tracker.step("retrieval_search"):
            # Si GPS disponible et filtre activé, on l'utilise
            if filter_gps and req.gps and req.gps.lat is not None and req.gps.lon is not None:
                result = search(embedding, lat=req.gps.lat, lon=req.gps.lon, filter_bool=True)
            else:
                # Sinon, recherche sans filtre GPS (coordonnées par défaut)
                logger.info("GPS non disponible ou filtre désactivé, recherche sans filtre GPS")
                result = search(embedding, lat=0.0, lon=0.0, filter_bool=False)
    except RuntimeError as e:
        logger.error("ChromaDB error: %s", e)
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        logger.error("Erreur lors de la recherche: %s", e)
        raise HTTPException(status_code=500, detail="Error during similarity search")

    # Étape 4 : Enrichissement avec les métadonnées
    with tracker.step("metadata_enrichment"):
        monument_id = result["monument_id"]
        score = result["score"]
        monument = MONUMENTS.get(monument_id) if monument_id else None

        if monument is None and monument_id is not None:
            logger.warning(f"Monument ID '{monument_id}' non trouvé dans monuments.json")

    # Étape 5 : Application du seuil de confiance et construction de la réponse
    with tracker.step("result_formatting"):
        recognized = (score >= CONFIDENCE_THRESHOLD) and (monument is not None)

        if recognized:
            response = RecognizeResponse(
                recognized=True,
                label=monument.get("name"),
                description=monument.get("description"),
                confidence=score, #ToDo : Normaliser le score pour qu'il soit entre 0 et 1 (par exemple,  étendre de 0.6 à 0.95 vers 0/1)
                monument_id=monument_id,
                monument_gps=MonumentGPS(
                    lat=monument.get("gps", {}).get("lat", 0.0),
                    lon=monument.get("gps", {}).get("lng", 0.0)
                ),
            )
        else:
            response = RecognizeResponse(
                recognized=False,
                label=None,
                description=None,
                confidence=score,
                monument_id=None,
                monument_gps=None,
            )
    
    # Finaliser le tracking et afficher le rapport
    tracker.finalize()
    
    return response
