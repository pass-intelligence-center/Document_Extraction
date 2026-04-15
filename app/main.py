import os
from pathlib import Path
import sys
from app.services import pdf_processor, encoder, processing_service
from app.clients import llm_client
from dotenv import load_dotenv
from Lieferscheine_auslesen.app.database.database_handler import DataBaseHandler
import core.custom_exceptions as C_Exceptions
import logging
import sys







load_dotenv()           # Nach .env suchen (hier API-Key) und schreibt in os.environ-Speicher.
# "." - Wird gesetzt, damit bei fehlendem Path der Default = None nicht greift. (./scans ist zum Probelauf in der IDE.)
SCAN_PATH = Path(os.getenv("SCAN_PATH", "./Lieferscheine_auslesen/data/scans")).absolute()
DB_PATH = Path(os.getenv("DB_PATH", "./Lieferscheine_auslesen/data")).absolute

# Bestimmt die Schwelle ab der ein LLM-Call zur OSD-Validierung gecallt wird. (if ALLOWED_CONFIDENCE < confidence: ...)
ALLOWED_CONFIDENCE = os.getenv("ALLOWED_CONFIDENCE")
OPEN_AI_MODEL = os.getenv("OPEN_AI_MODEL")
API_KEY = os.getenv("API_KEY")



# Hauptlogik
def main(db, LLM_Calls):
    
    try:
        # Es wird ein Set geholt mit ALLEN Namen in der Datenbank
        db_names = db.get_all_filenames()
        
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
        response = LLM_Calls.send_image_to_llm_for_read_out(b64_string_list = b64_string_list, temperature = 0)
        
        print(f"ausgewählte PDF: {chosen_pdf_name}")
        print(response)
        
        db.insert_file(chosen_pdf_name)
        
    

    # ========================================================================================
    # Hier muss statt der einzelnen Printbefehle noch ein sauberes Logging erfolgen.
    # ========================================================================================

    # Exception-Handling
    except FileNotFoundError as e:
        print(e)

    except ValueError as e:
        print(e)

    # Spezieller PDF-Fehler für jeweilige Zustände. 
    except C_Exceptions.PDFProcessingError as e:
        print(e, e.file_name)
    
    # Spezieller Fehler beim Kodieren into B64-string
    except C_Exceptions.ImageEncodingB64Error as e:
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
        db = DataBaseHandler(DB_Path = DB_PATH)
        LLM_Calls = llm_client.LLM_Calls(API_KEY=API_KEY, MODEL=OPEN_AI_MODEL)
        main(db, LLM_Calls)
    except EnvironmentError as e:
        print(e)
        sys.exit(1)
    except Exception as e:
        print(f"Ein unbekannter Fehler ist aufgetreten: {e}")
        sys.exit(1)

