# ========================================================================================
# Projektinterne Indipendencies importieren
# ========================================================================================
from app.database.database_handler import DataBaseHandler
import app.core.custom_exceptions as C_Exceptions
import app.core.config as config
from app.services import pdf_processor, processing_service, model_service   
from app.clients import llm_client
from shared.preprocessing import ImagePreprocessor


# ========================================================================================
# Projektexterne (Libs / Frameworks) importieren
# ========================================================================================
import os
from pathlib import Path
import sys
from dotenv import load_dotenv
import logging




# Hauptlogik
def main(process_service):
    
    try:
        process_service.start_activity()
        

    # TODO 
        # HIER LOGGING MUSS HIER EINGEFÜGT WERDEN
    # ========================================================================================
    # Abfangen der Fehler, die im laufenden Progamm aus unteschiedlichsten Gründen auftreten könnten
    # ========================================================================================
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
        # Root-Verzeichnis setzen. 
        BASE_DIR = Path(__file__).resolve().parent
        # Logger konfigurieren
        logger = logging.getLogger("Run-Alpha-Test")
        logger.setLevel(logging.INFO)
        
        # Ohne zusätzliche Infos, damit deine Zeile exakt so bleibt wie dein print()
        file_handler = logging.FileHandler(Path(BASE_DIR / "Alpha_Test.log"))    # schreibt in die Datei 'Alpha_Test.log'
        file_handler.setFormatter(logging.Formatter('%(message)s'))
        logger.addHandler(file_handler)

        # ===============================================================================
        # Umgebungsvariablen initialisieren.
        # ===============================================================================
        load_dotenv()           # Nach .env suchen (hier API-Key) und schreibt in os.environ-Speicher.
       
        SCAN_PATH = Path(os.getenv("SCAN_PATH", BASE_DIR / "data" / "scans")).absolute()          # "." - Wird gesetzt, damit bei fehlendem Path der Default = None nicht greift. (./scans ist zum Probelauf in der IDE.)
        DB_PATH = Path(os.getenv("DB_PATH", BASE_DIR / "data")).absolute()
        MODEL_DIRECTORY = Path(os.getenv("MODEL_DIRECTORY", BASE_DIR / "app" / "core" / "models")).absolute()


        # Bestimmt die Schwelle ab der ein LLM-Call zur OSD-Validierung gecallt wird. (if ALLOWED_CONFIDENCE < confidence: ...)
        ALLOWED_CONFIDENCE = os.getenv("ALLOWED_CONFIDENCE")
        # ALLOWED_CONFIDENCE wird hier umgewandelt in ein float
        ALLOWED_CONFIDENCE = float(ALLOWED_CONFIDENCE)
        MODEL = os.getenv("DEPLOYMENT_NAME")
        API_KEY = os.getenv("API_KEY")

        # ===============================================================================
        # Modell an das Directory anhängen und anschließende Prüfung des Pfades
        # ===============================================================================

        model_path = MODEL_DIRECTORY / "model.onnx"


        # ===============================================================================
        # Checken, ob alle Umgebungsvariablen existieren
        # ===============================================================================
        config.validate_config(SCAN_PATH=SCAN_PATH, DB_PATH=DB_PATH, ALLOWED_CONFIDENCE=ALLOWED_CONFIDENCE, MODEL=MODEL, API_KEY=API_KEY, MODEL_PATH=model_path)     


        # ===============================================================================
        # Benötigte Objekte instanzieren und an Processing_Service übergeben
        # ===============================================================================    
        db = DataBaseHandler(DB_PATH = DB_PATH)
        llm_calls = llm_client.LLM_Calls(API_KEY=API_KEY, MODEL=MODEL)
        cnn_model = model_service.ONNXWrapper(model_path=model_path)
        # resize_factor ist 3, da im Traning die Bilder immer um den Faktor 3 verkleinert wurden. - Genauso ist padding_color = 0.9, da es ebenfalls im Training auf diesem Wert lag. 
        img_preprocessor = ImagePreprocessor(resize_factor=3, padding_color=0.9)     
        pdf_handler = pdf_processor.PDFHandler(SCAN_PATH=SCAN_PATH)
        process_service = processing_service.Process_All(SCAN_PATH=SCAN_PATH, ALLOWED_CONFIDENCE=ALLOWED_CONFIDENCE, db=db, llm_calls=llm_calls, cnn_model = cnn_model, img_preprocessor = img_preprocessor, pdf_handler=pdf_handler, logger = logger)
        
        main(process_service)



    # ===============================================================================
    # "Fail-Fast-Prinzip"
    # ===============================================================================
    except C_Exceptions.EnvConstDoesNotExistError as e:
        print(e, e.missing_const)
        sys.exit(1)
    except Exception as e:
        print(f"Ein unbekannter Fehler ist aufgetreten: {e}")
        sys.exit(1)






# TODO
    # in environment (Docker-compose.yml) noch den Pfad zum preprocessing-file schreiben, damit Bilder in in trainingsumgebungstypische Bilder gewandelt werden. 