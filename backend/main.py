from fastapi import FastAPI
import uvicorn
from app.api import router as recognize_router
import base64

app = FastAPI(title="SMART Visit API")

# ── Routeurs ────────────────────────────────────────
app.include_router(recognize_router)


# ── Health check ────────────────────────────────────
@app.get("/health")
def health_check():
    return {"status": "ok"}


# ── Test endpoint pour vérifier la réception ────────
@app.post("/test-image")
async def test_image(data: dict):
    """Endpoint de test : vérifie que l'image et les données sont bien reçues"""
    try:
        image_b64 = data.get("image", "")
        gps = data.get("gps", {})
        metadata = data.get("metadata", {})
        
        # Vérifier que l'image base64 est valide
        image_size = len(image_b64)
        try:
            decoded = base64.b64decode(image_b64)
            decoded_size = len(decoded)
        except:
            decoded_size = 0
        
        return {
            "status": "received",
            "image_base64_length": image_size,
            "image_decoded_bytes": decoded_size,
            "gps_received": gps,
            "metadata_received": metadata,
            "image_format_valid": decoded_size > 0
        }
    except Exception as e:
        return {"status": "error", "detail": str(e)}




if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)