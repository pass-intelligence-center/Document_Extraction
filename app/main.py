import os
from pathlib import Path
import sys
from app.services import pdf_processor, processing_service
from app.clients import llm_client
from dotenv import load_dotenv
from Lieferscheine_auslesen.app.database.database_handler import DataBaseHandler
import core.custom_exceptions as C_Exceptions
import logging
import sys



# Hauptlogik
def main(Process_Service):
    
    try:
        Process_Service.start_activity()
        
    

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


        # ===============================================================================
        # Umgebungsvariablen initialisieren.
        # ===============================================================================


        load_dotenv()           # Nach .env suchen (hier API-Key) und schreibt in os.environ-Speicher.
        # "." - Wird gesetzt, damit bei fehlendem Path der Default = None nicht greift. (./scans ist zum Probelauf in der IDE.)
        SCAN_PATH = Path(os.getenv("SCAN_PATH", "./Lieferscheine_auslesen/data/scans")).absolute()
        DB_PATH = Path(os.getenv("DB_PATH", "./Lieferscheine_auslesen/data")).absolute()

        # Bestimmt die Schwelle ab der ein LLM-Call zur OSD-Validierung gecallt wird. (if ALLOWED_CONFIDENCE < confidence: ...)
        ALLOWED_CONFIDENCE = os.getenv("ALLOWED_CONFIDENCE")
        OPEN_AI_MODEL = os.getenv("OPEN_AI_MODEL")
        API_KEY = os.getenv("API_KEY")



        # ===============================================================================
        # Benötigte Objekte instanzieren und an Processing_Service übergeben
        # ===============================================================================

        encoder.validate_config(SCAN_PATH=SCAN_PATH)     
        DB = DataBaseHandler(DB_Path = DB_PATH)
        LLM_Calls = llm_client.LLM_Calls(API_KEY=API_KEY, MODEL=OPEN_AI_MODEL)
        PDF_Handler = pdf_processor.PDF_Handler(SCAN_PATH=SCAN_PATH, ALLOWED_CONFIDENCE=ALLOWED_CONFIDENCE, DB=DB, LLM_Calls=LLM_Calls)
        Process_Service = processing_service.Process_All(SCAN_PATH=SCAN_PATH, ALLOWED_CONFIDENCE=ALLOWED_CONFIDENCE, DB=DB, LLM_Calls=LLM_Calls, PDF_Handler=PDF_Handler)
        main(Process_Service)

    except EnvironmentError as e:
        print(e)
        sys.exit(1)
    except Exception as e:
        print(f"Ein unbekannter Fehler ist aufgetreten: {e}")
        sys.exit(1)

