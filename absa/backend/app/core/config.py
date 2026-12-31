import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

BACKEND_ROOT = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_ROOT.parent
WORKSPACE_ROOT = PROJECT_ROOT.parent
RESEARCH_PROJECT_ROOT = WORKSPACE_ROOT / "Skripsi_Code" / "Eksekusi"
RESEARCH_ROOT = RESEARCH_PROJECT_ROOT / "Code" / "uji coba dataset" / "dataset"
RAW_SOURCE_ROOT = RESEARCH_ROOT.parent / "raw data"
MODEL_ROOT = RESEARCH_ROOT / "model"
DATA_ROOT = BACKEND_ROOT / "data"
RAW_DATA_ROOT = DATA_ROOT / "raw"
PROCESSED_DATA_ROOT = DATA_ROOT / "processed"

FRONTEND_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "SENTIMIND_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if origin.strip()
]
