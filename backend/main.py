from fastapi import FastAPI
from app.api import router as recognize_router

app = FastAPI(title="SMART Visit API")

# ── Routeurs ────────────────────────────────────────
app.include_router(recognize_router)


# ── Health check ────────────────────────────────────
@app.get("/health")
def health_check():
    return {"status": "ok"}