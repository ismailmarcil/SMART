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

from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional

from app.recognition import process_recognition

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
    gps: Optional[GPSData] = None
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
    Si les coordonnées GPS ne sont pas fournies, le filtrage GPS est désactivé.
    """
    # filter_gps = req.gps is not None #True si fournie, False sinon
    filter_gps = False # Désactiver le filtrage GPS pour les tests initiaux
    return process_recognition(req, filter_gps=filter_gps)
