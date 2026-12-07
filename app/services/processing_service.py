from app.services import encoder
from app.core.time_utils import WaitService
from app.services.model_service import InterpretPrediction



class Process_All():
    def __init__(self, SCAN_PATH, ALLOWED_CONFIDENCE, db, llm_calls, cnn_model, img_preprocessor, pdf_handler, logger):
        # Umgebungsvariablen übergeben und in der Klasse als Instanzvariable setzen
        self.SCAN_PATH = SCAN_PATH
        self.ALLOWED_CONFIDENCE = ALLOWED_CONFIDENCE
        
        # Objekte übergeben (Abhängigkeiten) und als Instanzvariable setzen
        self.db = db
        self.llm_calls = llm_calls
        self.cnn_model = cnn_model
        self.img_preprocessor = img_preprocessor
        self.pdf_handler = pdf_handler
        self.logger = logger
        self.missing_names = []             # Instanzvariable, damit zur laufzeit nur EINMAL pro Feststellung dies berechnet werden muss.

    

    # Hier ist eine Mock-Funktion für den Mock-Test
    def mock_send_images(self, b64_string_list, temperature = 0):
        return "MOCK_RESPONSE. Dokument erfolgreich simuliert! "
    
    # Watcher auf das Verzeichnis. 
    def _deamon_activity(self):

        self.logger.info(f"Deamon wurde ausgeführt!")
        
        # Es wird ein Set geholt mit ALLEN Namen in der Datenbank
        db_names = self.db.get_all_filenames()

        # Ein Set wird geholt und als Instanzattribut geschrieben für späteren Check + Übergabe.
        self.missing_names = self.pdf_handler.check_with_db(db_names=db_names)

        

    # =========================================================================================================
    # Der eigentliche Prozessstart und die Koordination sowie Orchestrierung aller Objekte findet hier statt. 
    # =========================================================================================================
    def start_activity(self):
        
        
        # Kleine Funktion, die hier mehrmals aufgerufen wird / werden kann. 
        def get_doc():
            
            # Hier wird der Name aus dem Set gepoppt. Zur weiteren Verarbeitung. 
            chosen_doc_name = self.missing_names.pop()
            # Dokument wird hier eigentlich im RAM geöffnet und in einem Stream über fitz gehalten.
            doc, chosen_doc_name = self.pdf_handler.acquire_pdf_stream(chosen_doc_name)

            self.logger.info(f"Folgendes Dokument wird bearbeitet: {chosen_doc_name}.")

            return chosen_doc_name, doc
        

        # Äußere Schleife (Endlosschleife, die das Programm am Leben hält.)
        while True:    
            
            self.logger.info(f"Die Anzahl an zu verarbeitenden Dokumenten, bevor es losgeht: {len(self.missing_names)}")
            # Innere Schleife (Deamon-Schleife) -> Läuft, BIS ein Element in dem set (missing_names)ist.
            while not self.missing_names:
            
                self._deamon_activity()

                WaitService.time_out(timeout_seconds=1.0)


            # TODO 
                # Hier könnte in der Theorie eine Multiprocessing eingeführt werden. um den selben Prozess MEHRFACH zu starten (falls mehrere Dateien vorhanden sind)

            
            
            chosen_doc_name, doc = get_doc()

            # ================================================================================================================================
            # Innere Schleife, die die Logik und das behandeln PRO PDF-Dokument steuert! 
            # ================================================================================================================================
            status = "START"
            loop_counter = 0
            predicted_angle_list = []
            confidence_ok_list = []
            # Nur für die Evaluierung der aktuellen Strategie:
            confidence_values = []

            while status in ["START", "CONTINUE"]:


                # Die erste Seite des Dokuments wird extrahiert und als Image-Objekt zurückgegeben. 
                img = self.pdf_handler.first_page_to_png(doc)


                # Hier wird das Bild noch für das CNN vorbereitet. - Rückgabe ist ein Numpy-Array.
                preprocessed_img = self.img_preprocessor.preprocess(img)            # Bleibt in der Schleife, da hier random das Bild gepaddet wird. 
                # Ergebnis: (1, 3, Width, Height) und um den Faktor 3 in den Dimensionen (2, 3) verringert. 

                # CNN-Model wird aufgerufen und das Bild für einen Forwardpass übergeben. - Die Prediction wurde schon in ein Softmax gelegt. 
                prediction = self.cnn_model(preprocessed_img)


                # Logik, um das weitere Vorgehen zu steuern
                predicted_angle, confidence_cnn = InterpretPrediction.process_prediction(prediction)
                predicted_angle_list.append(predicted_angle)
                confidence_values.append(confidence_cnn)


                # Schauen, ob der Wert der Confidence über der Verlangten Schwelle liegt. - Schließlich aufnehmen in die Liste
                confidence_ok = InterpretPrediction.check_confidence(confidence_cnn=confidence_cnn, ALLOWED_CONFIDENCE=self.ALLOWED_CONFIDENCE)
                confidence_ok_list.append(confidence_ok)


                status, loop_counter = InterpretPrediction.evaluate_stategy(predicted_angle_list=predicted_angle_list, loop_counter=loop_counter, confidence_ok_list=confidence_ok_list)

                
                if status == "SUCCESS":
                    doc = self.pdf_handler.rotate_pdf(doc, predicted_angle)
                    self.pdf_handler.save_pdf_doc(doc, chosen_doc_name)
                    
                    self.logger.info(f"Der Status der Evaluierungsmethodik ist: {status}")
                    self.logger.info(f"Die Confidence über die 5 Durchläufe: {confidence_values}")
                    self.logger.info(f"Die vorausgesagten Winkel über die 5 Durchläufe: {predicted_angle_list}")
                    break
                
            
                if status.startswith("REJECT"):
                    doc.close()
                    # TODO
                        # Logik einfallen lassen, um mit aussortierten Dateien umzugehen. - derzeit wird jetzt nur die nächste Datei verarbeitet. 
                    self.logger.info(f"Der Status der Evaluierungsmethodik ist: {status}")
                    self.logger.info(f"Die Confidence über die 5 Durchläufe: {confidence_values}")
                    self.logger.info(f"Die vorausgesagten Winkel über die 5 Durchläufe: {predicted_angle_list}")
                    
    
                    # Sicherheitsabfrage, um abzuklären, dass nur ein neues Dokument geholt wird, wenn die Liste noch voll ist. 
                    if len(self.missing_names) > 0:
                        self.logger.info(f"Anzahl der Dokumente: {self.missing_names}")
                        chosen_doc_name, doc = get_doc()

                        # Hier werden Variablen wieder auf den Ursprung zurückgesetzt
                        status = "START"
                        loop_counter = 0
                        predicted_angle_list = []
                        confidence_ok_list = []
                        confidence_values = []
                    
                    else:
                        # Letzte Datei im Set -> Springen zurück in die Endlosschleife.
                        break
                        
                
                

                if status == "ROTATE_DOC_90_DEGREES":
                    doc = self.pdf_handler.rotate_pdf(doc, 270)         # 270°, da die Funktion die aktuelle Rotation erwartet. und nur so 90° gedreht wird.
                    
                    self.pdf_handler.save_pdf_doc(doc, chosen_doc_name)
                    doc.close()
                    predicted_angle_list = []
                    confidence_ok_list = []
                    
                    self.logger.info(f"Der Status der Evaluierungsmethodik ist: {status}")
                    
                    # Strategie-Evaluierung
                    self.logger.info(f"Die Confidence über die 5 Durchläufe: {confidence_values}")
                    self.logger.info(f"Die vorausgesagten Winkel über die 5 Durchläufe: {predicted_angle_list}")

                    # Warten, bis das gedrehte Dokument wirklich gespeichert wurde, bevor es erneut geöffnet wird.
                    WaitService.time_out(timeout_seconds=0.3)

                    # Neues, gedrehtes Dokument holen. 
                    doc, chosen_doc_name = self.pdf_handler.acquire_pdf_stream(chosen_doc_name)
                    status = "CONTINUE"                 # Damit die Schleife weiterläuft, statt abzubrechen. 
                    loop_counter = 0
                    
            

            if status.startswith("REJECT"):
                self.logger.info("Keine unverarbeiteten Dateien im Verzeichnis, springe zurück zum Deamon.\n")
                continue
            

            self.logger.info(f"Status: {status} | doc: {doc}")
            images_list = self.pdf_handler.convert_to_png_list(doc, chosen_doc_name)
                       
            
            # Eine Liste mit allen kodierten Bildern wird geholt, chosen_pdf_name wird hier als file_name-attribut übergeben, um im Falle eines Fehlers den passenden Dateinamen zu haben!
            b64_string_list = encoder.encode_image(images_list = images_list, file_name = chosen_doc_name)


            self.llm_calls.send_image_to_llm_for_read_out = self.mock_send_images
            
            # Die Antwort des LLMs wird auf Basis der geholten Liste generiert
            response = self.llm_calls.send_image_to_llm_for_read_out(b64_string_list = b64_string_list, temperature = 0)       


            self.logger.info(f"Die Antwort Des Modells: {response}\n")
                        

            # verarbeitetes File wird in DB eingetragen. 
            self.db.insert_file(chosen_doc_name)




