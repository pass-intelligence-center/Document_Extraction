import os
from pathlib import Path
import app.core.custom_exceptions as C_Exceptions



def validate_config(SCAN_PATH, DB_PATH, ALLOWED_CONFIDENCE, OPEN_AI_MODEL, API_KEY, MODEL_PATH):
    
    required_constants = {
        "SCAN_PATH": SCAN_PATH, 
        "DB_PATH": DB_PATH, 
        "ALLOWED_CONFIDENCE": ALLOWED_CONFIDENCE, 
        "OPEN_AI_MODEL": OPEN_AI_MODEL, 
        "API_KEY": API_KEY,
        "MODEL_PATH": MODEL_PATH
    }

    missing = [name for name, value in required_constants.items() if not value]

    if missing:
        raise C_Exceptions.EnvConstDoesNotExistError("Kritischer Fehler: Eine oder mehrere Variablen konten nicht gefunden werden / wurden nicht initialisiert.", missing)


