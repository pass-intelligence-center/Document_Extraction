from app.services import encoder
from app.core.time_utils import WaitService



class Process_All():
    def __init__(self, SCAN_PATH, ALLOWED_CONFIDENCE, db, llm_calls, cnn_model, pdf_handler):
        # Umgebungsvariablen übergeben und in der Klasse als Instanzvariable setzen
        self.SCAN_PATH = SCAN_PATH
        self.ALLOWED_CONFIDENCE = ALLOWED_CONFIDENCE
        
        # Objekte übergeben (Abhängigkeiten) und als Instanzvariable setzen
        self.db = db
        self.llm_calls = llm_calls
        self.cnn_model = cnn_model
        self.pdf_handler = pdf_handler
        self.missing_names = []

    
    def _deamon_activity(self):
        
        # Es wird ein Set geholt mit ALLEN Namen in der Datenbank
        db_names = self.db.get_all_filenames()

        # Ein Set wird geholt und als Instanzattribut geschrieben für späteren Check + Übergabe.
        self.missing_names = self.pdf_handler.check_with_db(db_names=db_names)

        

    # =========================================================================================================
    # Der eigentliche Prozessstart und die Koordination sowie Orchestrierung aller Objekte findet hier statt. 
    # =========================================================================================================
    def start_activity(self):
        
        # Äußere Schleife (Endlosschleife, die das Programm am Leben hält. )
        while True:    
            
            # Innere Schleife (Deamon-Schleife) -> Läuft, BIS ein Element in dem set (missing_names)ist.
            while not self.missing_names:
            
                self._deamon_activity()

                WaitService.time_out(timeout_seconds=1.0)


            # TODO 
                # Hier könnte in der Theorie eine Multiprocessing eingeführt werden. um den selben Prozess MEHRFACH zu starten (falls mehrere Dateien vorhanden sind)



            # TODO Hier die Try-exccept für lesen einer noch speichernden datei
            # Name der ausgewählten PDF sowie eine Liste an JPG-Bildern (aus dem urspr. PDF) werden geholt und das aktualisierte missing_names_set durch .pop() in der aufgerufenen Funktion.
            doc, chosen_doc_name, self.missing_names = self.pdf_handler.pdf_to_ram_bytes(missing_names=self.missing_names)


            if not images_list:
                # TODO:
                    # Hier eine Logik für abgebrochene Dateien überlegen und implementieren
                pass
            
            
            # Eine Liste mit allen kodierten Bildern wird geholt, chosen_pdf_name wird hier als file_name-attribut übergeben, um im Falle eines Fehlers den passenden Dateinamen zu haben!
            b64_string_list = encoder.encode_image(images_list = images_list, file_name = chosen_pdf_name)



            # Die Antwort des LLMs wird auf Basis der geholten Liste generiert
            response = self.llm_calls.send_image_to_llm_for_read_out(b64_string_list = b64_string_list, temperature = 0)       

            # TODO 
                # Hier statt des Prints das Logging einfügen. 
            print(f"ausgewählte PDF: {chosen_pdf_name}")
            print(response)
            

            # verarbeitetes File wird in DB eingetragen. 
            self.db.insert_file(chosen_pdf_name)



            # TODO Hier muss self.missing_names um das 1. Element verringern.


