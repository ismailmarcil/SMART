from fastapi import FastAPI, File, UploadFile, Form
from pydantic import BaseModel
from typing import Optional

app = FastAPI(title="SMART Visit API")

class MonumentGPS(BaseModel):
    lat: float
    lng: float

class RecognizeResponse(BaseModel):
    recognized: bool
    monument_id: Optional[str] = None
    label: Optional[str] = None
    description: Optional[str] = None
    confidence: Optional[float] = None
    monument_gps: Optional[MonumentGPS] = None

@app.get("/health")
def health_check():
    return {"status": "ok"}

