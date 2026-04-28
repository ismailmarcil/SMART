from fastapi import FastAPI
import uvicorn
from app.api import router as recognize_router

app = FastAPI(title="SMART Visit API")

# ── Routeurs ────────────────────────────────────────
app.include_router(recognize_router)


# ── Health check ────────────────────────────────────
@app.get("/health")
def health_check():
    return {"status": "ok"}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)