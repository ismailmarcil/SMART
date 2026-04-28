"""
app/api.py — Routeur FastAPI pour l'endpoint POST /recognize.

Orchestre le pipeline de reconnaissance :
  1. Validation & décodage de l'image (base64 → PIL Image)
  2. Extraction de l'embedding via DINOv2        (app/model.py)
  3. Recherche par similarité dans ChromaDB       (app/retrieval.py)
  4. Enrichissement avec les métadonnées           (monuments.json)
  5. Application du seuil de confiance
  6. Construction de la réponse au format du contrat API
"""

import base64
import io
import json
import os
import logging
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Optional
from PIL import Image

from app.model import embed_image
from app.retrieval import search

# ──────────────────────────────────────────────
# Configuration
# ──────────────────────────────────────────────

logger = logging.getLogger(__name__)

CONFIDENCE_THRESHOLD = float(os.getenv("CONFIDENCE_THRESHOLD", "0.85"))
MONUMENTS_PATH = Path(__file__).resolve().parent.parent / "monuments.json"

with open(MONUMENTS_PATH) as f:
    MONUMENTS: dict = json.load(f)

# ──────────────────────────────────────────────
# Schémas Pydantic (alignés sur api-contract.md)
# ──────────────────────────────────────────────

class GPSData(BaseModel):
    lat: float
    lon: float
    accuracy_m: Optional[float] = None

class RequestMetadata(BaseModel):
    timestamp: Optional[str] = None
    image_width: Optional[int] = None
    image_height: Optional[int] = None

class RecognizeRequest(BaseModel):
    image: str  # image JPEG encodée en base64
    gps: GPSData
    metadata: Optional[RequestMetadata] = None


class MonumentGPS(BaseModel):
    lat: float
    lon: float


class RecognizeResponse(BaseModel):
    recognized: bool
    label: Optional[str] = None
    description: Optional[str] = None
    confidence: float
    monument_id: Optional[str] = None
    monument_gps: Optional[MonumentGPS] = None


# ──────────────────────────────────────────────
# Routeur
# ──────────────────────────────────────────────

router = APIRouter()


@router.post("/recognize", response_model=RecognizeResponse)
async def recognize(req: RecognizeRequest):
    """
    Reçoit une image (base64) + coordonnées GPS depuis le front mobile,
    et retourne le bâtiment reconnu (ou `recognized: false`).
    """

    # ── Étape 1 : Décodage de l'image base64 → PIL Image ────────────
    try:
        image_bytes = base64.b64decode(req.image)
        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except Exception as e:
        logger.warning("Image non décodable : %s", e)
        raise HTTPException(
            status_code=422,
            detail={"error": "invalid_image", "detail": str(e)},
        )

    # ── Étape 2 : Extraction de l'embedding via DINOv2 ──────────────
    try:
        embedding = embed_image(image)
    except Exception as e:
        logger.error("Erreur lors de l'extraction de l'embedding: %s", e)
        raise HTTPException(status_code=500, detail="Error generating embedding")

    # ── Étape 3 : Recherche par similarité dans ChromaDB ────────────
    try:
        result = search(embedding,lat=req.gps.lat, lon=req.gps.lon)
    except RuntimeError as e:
        logger.error("ChromaDB error: %s", e)
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        logger.error("Erreur lors de la recherche: %s", e)
        raise HTTPException(status_code=500, detail="Error during similarity search")

    # ── Étape 4 : Enrichissement avec les métadonnées ────────────────
    monument_id = result["monument_id"]
    score = result["score"]
    monument = MONUMENTS.get(monument_id)

    if monument is None and monument_id is not None:
        logger.warning(f"Monument ID '{monument_id}' non trouvé dans monuments.json")

    # ── Étape 5 : Application du seuil de confiance ─────────────────
    recognized = (score >= CONFIDENCE_THRESHOLD) and (monument is not None)

    # ── Étape 6 : Construction de la réponse ─────────────────────────
    if recognized:
        return RecognizeResponse(
            recognized=True,
            label=monument.get("name"),
            description=monument.get("description"),
            confidence=score,
            monument_id=monument_id,
            monument_gps=MonumentGPS(
                lat=monument.get("gps", {}).get("lat", 0.0),
                lon=monument.get("gps", {}).get("lng", 0.0)
            ),
        )
    else:
        return RecognizeResponse(
            recognized=False,
            label=None,
            description=None,
            confidence=score,
            monument_id=None,
            monument_gps=None,
        )
