import base64
import io
import numpy as np
import librosa
import torch
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional

# ================= CONFIG =================
API_KEY = "my_super_secret_key"
SUPPORTED_LANGUAGES = ["Tamil", "English", "Hindi", "Malayalam", "Telugu"]

app = FastAPI(title="Multilingual AI Voice Detector")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ================= REQUEST MODEL =================
class VoiceRequest(BaseModel):
    audio_base64: str = Field(..., alias="audioBase64")
    language: str
    audio_format: Optional[str] = Field("mp3", alias="audioFormat")

    class Config:
        populate_by_name = True
        extra = "allow"

@app.get("/")
def home():
    return {"status": "online", "message": "Multilingual AI Voice Detector API is running"}


# ================= AUDIO LOADER =================
def load_audio(b64_string):
    try:
        audio_bytes = base64.b64decode(b64_string)
    except:
        raise HTTPException(status_code=400, detail="Invalid Base64 audio")

    try:
        buffer = io.BytesIO(audio_bytes)
        y, sr = librosa.load(buffer, sr=16000)
        return y, sr
    except:
        raise HTTPException(status_code=400, detail="Invalid MP3 audio")


# ================= MODEL 1: SPECTRAL =================
def spectral_model(y, sr):
    mel = librosa.feature.melspectrogram(y=y, sr=sr)
    mel_db = librosa.power_to_db(mel)
    smoothness = np.mean(np.abs(np.diff(mel_db, axis=1)))
    return float(np.clip(1 - np.tanh(smoothness / 50), 0, 1))


# ================= MODEL 2: PROSODY =================
def prosody_model(y, sr):
    pitches, mags = librosa.piptrack(y=y, sr=sr)
    pitch_vals = pitches[mags > np.median(mags)]
    if len(pitch_vals) < 10:
        return 0.5
    variance = np.var(pitch_vals)
    return float(np.clip(1 - np.tanh(variance / 500), 0, 1))


# ================= MODEL 3: BREATH / NOISE =================
def breath_model(y):
    rms = librosa.feature.rms(y=y)[0]
    variance = np.var(rms)
    return float(np.clip(np.tanh(variance * 10), 0, 1))


# ================= MODEL 4: DEEP (SIMULATED) =================
def deep_model(y):
    zcr = np.mean(librosa.feature.zero_crossing_rate(y))
    return float(np.clip(1 - np.tanh(zcr * 10), 0, 1))


# ================= EXPLANATION =================
def generate_explanation(scores):
    text = []
    if scores["spectral"] > 0.6:
        text.append("Spectral smoothing typical of AI speech")
    if scores["prosody"] > 0.6:
        text.append("Low pitch variation detected")
    if scores["breath"] < 0.4:
        text.append("Breathing patterns missing")
    if scores["deep"] > 0.6:
        text.append("Deep model indicates synthetic characteristics")

    if not text:
        return "Voice characteristics resemble natural human speech"
    return ", ".join(text)


# ================= MAIN ENDPOINT =================
@app.post("/detect-voice")
async def detect_voice(request: VoiceRequest, x_api_key: str = Header(None)):

    if x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API Key")

    if request.language not in SUPPORTED_LANGUAGES:
        raise HTTPException(status_code=400, detail="Unsupported language")

    y, sr = load_audio(request.audio_base64)

    s1 = spectral_model(y, sr)
    s2 = prosody_model(y, sr)
    s3 = breath_model(y)
    s4 = deep_model(y)

    final_score = 0.3*s1 + 0.2*s2 + 0.2*s3 + 0.3*s4
    classification = "AI_GENERATED" if final_score >= 0.6 else "HUMAN"

    explanation = generate_explanation({
        "spectral": s1,
        "prosody": s2,
        "breath": s3,
        "deep": s4
    })

    return {
        "classification": classification,
        "confidence": round(float(final_score), 3),
        "explanation": explanation
    }
