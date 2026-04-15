import base64
from pathlib import Path
import os
import app.core.custom_exceptions as C_Exceptions



EXTENSIONS = ("*.png", "*.jpg", "*.jpeg", "*.gif", "*.webp")


def encode_image(images_list : list, file_name: str) -> list:
    """Konvertiere Bild zu Base64"""
    base_64_list = []
    
    for image in images_list:
        base_64_string = base64.b64encode(image).decode('utf8')
        base_64_list.append(base_64_string)
    

    if not base_64_list:
        raise C_Exceptions.ImageEncodingB64Error("Beim Kodieren des Bildes in einen B64-String ist ein Fehler unterlaufen.", file_name = file_name)
        # TODO
            # Hier muss eine Logik eingebaut werden für das Logging des jeweiligen Fehlers.


    return base_64_list 




# Hier erstmal auskommentiert, falls es noch gebraucht wird. 
"""def get_image(SCAN_PATH : Path) -> Path:
    image_paths = (img for ext in EXTENSIONS for img in SCAN_PATH.glob(ext))
    image_path = next(image_paths, None)

    if not image_path:
        raise FileNotFoundError("Es befindet sich kein Bildformat im Verzeichnis")  # Fehler wird geschmissen, falls kein Bild da ist. - Wir lassen ihn in die main() blubbern
    

    return image_path"""


def validate_config(SCAN_PATH : Path):
    """Prüft beim Start, ob alles da ist. (Fail Fast)"""
    if not SCAN_PATH.exists():
        raise RuntimeError(f"Kritischer Fehler: Pfad {SCAN_PATH} existiert nicht, oder konnte nicht gefunden werden")

