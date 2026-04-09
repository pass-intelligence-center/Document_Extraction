import os
from pathlib import Path
import sys
from core import encoder
from utils import pdf_processor
from api import llm_client
from dotenv import load_dotenv
from database_handler import DataBaseHandler
import logging






load_dotenv()           # Nach .env suchen (hier API-Key) und schreibt in os.environ-Speicher.
# "." - Wird gesetzt, damit bei fehlendem Path der Default = None nicht greift. (./scans ist zum Probelauf in der IDE.)
SCAN_PATH = Path(os.getenv("SCAN_PATH", "./Lieferscheine_auslesen/scans")).absolute()

# Bestimmt die Schwelle ab der ein LLM-Call zur OSD-Validierung gecallt wird. (if ALLOWED_CONFIDENCE < confidence: ...)
ALLOWED_CONFIDENCE = 25.0



# Hauptlogik
def main(db):
    
    try:
        # Es wird ein Set geholt mit ALLEN Namen in der Datenbank
        db_names = db._get_all_filenames()
        
        # Das Objekt PDF_Handler wird erstellt
        PDF_Handler = pdf_processor.PDF_Handler(SCAN_PATH=SCAN_PATH, db_names = db_names, allowed_confidence = ALLOWED_CONFIDENCE)
        
        # Name der ausgewählten PDF sowie eine Liste an jpg-bildern (aus dem urspr. PDF) werden geholt.
        images_list, chosen_pdf_name = PDF_Handler.pdf_to_ram_bytes()
        """image_path = encoder.get_image(SCAN_PATH=SCAN_PATH)"""
        
        # Eine Liste mit allen kodierten Bildern wird geholt
        b64_string_list = encoder.encode_image(images_list = images_list)
        
        # Die Antwort des LLMs wird auf Basis der geholten Liste generiert
        response = llm_client.send_image_to_llm(b64_string_list = b64_string_list)
        
        print(f"ausgewählte PDF: {chosen_pdf_name}")
        print(response)
        
        db._insert_file(chosen_pdf_name)
        
    

    # Exception-Handling
    except FileNotFoundError as e:
        print(e)

    except ValueError as e:
        print(e)

    except Exception as e:
        import traceback
        print("\n--- Der Echte Fehler ---")
        traceback.print_exc()
        print("------------------------\n")
        print(f"Ein unbekannter Fehler ist aufgetreten: {e}")





if __name__ == "__main__":
    try:
        encoder.validate_config(SCAN_PATH=SCAN_PATH)       # check first
        db = DataBaseHandler()
        main(db)
    except EnvironmentError as e:
        print(e)
        sys.exit(1)
    except Exception as e:
        print(f"Ein unbekannter Fehler ist aufgetreten: {e}")
        sys.exit(1)

