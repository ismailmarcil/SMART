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

# ──────────────────────────────────────────────
# Configuration
# ──────────────────────────────────────────────

logger = logging.getLogger(__name__)

CONFIDENCE_THRESHOLD = float(os.getenv("CONFIDENCE_THRESHOLD", "0.75"))
MONUMENTS_PATH = Path(__file__).resolve().parent.parent / "monuments.json"

# ──────────────────────────────────────────────
# Schémas Pydantic (alignés sur api-contract.md)
# ──────────────────────────────────────────────

class GPSData(BaseModel):
    lat: float
    lon: float
    accuracy_m: Optional[float] = None


class RecognizeRequest(BaseModel):
    image: str  # image JPEG encodée en base64
    gps: GPSData
    metadata: dict = Field(default_factory=dict)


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
    # TODO: Appeler app/model.py → embed_image(image)
    #   embedding = embed_image(image)
    #
    # embed_image() doit :
    #   - Appliquer le preprocessing DINOv2 (resize 224×224, normalize)
    #   - Passer l'image dans le modèle ViT-S/14
    #   - Retourner le vecteur embedding normalisé (F.normalize)

    # ── Étape 3 : Recherche par similarité dans ChromaDB ────────────
    # TODO: Appeler app/retrieval.py → search(embedding, gps=req.gps)
    #   results = search(embedding, gps=req.gps)
    #
    # search() doit :
    #   - Interroger la collection ChromaDB avec l'embedding
    #   - (Optionnel V1) Filtrer par rayon GPS via métadonnées `where`
    #   - Retourner le top-1 : { monument_id, score }
    #   - `score` = similarité cosinus ∈ [0, 1]

    # ── Étape 4 : Enrichissement avec les métadonnées ────────────────
    # TODO: Charger monuments.json et récupérer label, description, gps
    #   du monument identifié par `monument_id`.
    #
    # Exemple attendu de monuments.json :
    # {
    #   "insa-batA-001": {
    #     "name": "Bâtiment A — INSA Lyon",
    #     "description": "Bâtiment principal du département informatique...",
    #     "gps": { "lat": 45.7813, "lng": 4.8716 }
    #   }
    # }
    #
    #   monument = load_monument_metadata(monument_id)

    # ── Étape 5 : Application du seuil de confiance ─────────────────
    # TODO: Comparer `score` au CONFIDENCE_THRESHOLD.
    #   recognized = score >= CONFIDENCE_THRESHOLD

    # ── Étape 6 : Construction de la réponse ─────────────────────────
    # TODO: Remplacer ce bloc par la vraie logique une fois les étapes
    #       2-5 branchées. Le code ci-dessous est un placeholder
    #       pour que l'endpoint soit appelable pendant le développement.

    # ----- PLACEHOLDER : à supprimer quand les services sont prêts -----
    return RecognizeResponse(
        recognized=False,
        label=None,
        description=None,
        confidence=0.0,
        monument_id=None,
        monument_gps=None,
    )
    # -------------------------------------------------------------------

    # ----- CODE CIBLE (décommenter quand les étapes 2-5 sont prêtes) ---
    #
    # if recognized:
    #     return RecognizeResponse(
    #         recognized=True,
    #         label=monument["name"],
    #         description=monument["description"],
    #         confidence=score,
    #         monument_id=monument_id,
    #         monument_gps=MonumentGPS(
    #             lat=monument["gps"]["lat"],
    #             lon=monument["gps"]["lng"],
    #         ),
    #     )
    # else:
    #     return RecognizeResponse(
    #         recognized=False,
    #         label=None,
    #         description=None,
    #         confidence=score,
    #         monument_id=None,
    #         monument_gps=None,
    #     )
    # -------------------------------------------------------------------
