import os
from pathlib import Path
import sys
from core import encoder
from utils import pdf_processor
from api import llm_client
from dotenv import load_dotenv
from database_handler import DataBaseHandler
import logging
import sys







load_dotenv()           # Nach .env suchen (hier API-Key) und schreibt in os.environ-Speicher.
# "." - Wird gesetzt, damit bei fehlendem Path der Default = None nicht greift. (./scans ist zum Probelauf in der IDE.)
SCAN_PATH = Path(os.getenv("SCAN_PATH", "./Lieferscheine_auslesen/scans")).absolute()

# Bestimmt die Schwelle ab der ein LLM-Call zur OSD-Validierung gecallt wird. (if ALLOWED_CONFIDENCE < confidence: ...)
ALLOWED_CONFIDENCE = 25.0
OPEN_AI_MODEL = "gpt-4o"



# Hauptlogik
def main(db, LLM_Calls):
    
    try:
        print(f"System: {sys.executable}")
        # Es wird ein Set geholt mit ALLEN Namen in der Datenbank
        db_names = db._get_all_filenames()
        
        # Das Objekt PDF_Handler wird erstellt
        PDF_Handler = pdf_processor.PDF_Handler(SCAN_PATH=SCAN_PATH, db_names = db_names, allowed_confidence = ALLOWED_CONFIDENCE, LLM_Calls=LLM_Calls)
        
        # Name der ausgewählten PDF sowie eine Liste an jpg-bildern (aus dem urspr. PDF) werden geholt.
        images_list, chosen_pdf_name = PDF_Handler.pdf_to_ram_bytes()
        
        if not images_list:
            # TODO Logik für abgebrochene Dateien überlegen und implementieren. 
                
            pass
        
        # Eine Liste mit allen kodierten Bildern wird geholt
        b64_string_list = encoder.encode_image(images_list = images_list)
        

        # Die Antwort des LLMs wird auf Basis der geholten Liste generiert
        response = LLM_Calls.send_image_to_llm_for_read_out(b64_string_list = b64_string_list, model = OPEN_AI_MODEL, temperature = 0)
        
        print(f"ausgewählte PDF: {chosen_pdf_name}")
        print(response)
        
        db._insert_file(chosen_pdf_name)
        
    

    # Exception-Handling
    except FileNotFoundError as e:
        print(e)

    except ValueError as e:
        print(e)

    # Spezieller PDF-Fehler für jeweilige Zustände. 
    except pdf_processor.PDFProcessingError as e:
        print(e, e.file_name)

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
        LLM_Calls = llm_client.LLM_Calls()
        main(db, LLM_Calls)
    except EnvironmentError as e:
        print(e)
        sys.exit(1)
    except Exception as e:
        print(f"Ein unbekannter Fehler ist aufgetreten: {e}")
        sys.exit(1)

