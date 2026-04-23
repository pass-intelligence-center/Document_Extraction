import fitz
import os
from pathlib import Path
from PIL import Image
import pytesseract
import platform
import io
from app.services import encoder 
import app.core.custom_exceptions as C_Exceptions
from app.core.time_utils import WaitService





class PDFHandler():
    def __init__(self, SCAN_PATH, ALLOWED_CONFIDENCE : float, llm_calls):
        
        self.SCAN_PATH = SCAN_PATH

        # Ein Dictionary wird erstellt, um die Dateinamen mit dem absoluten Pfad zu "verknüpfen" (wird ).
        self.PATH_MAP = {}



    def acquire_pdf_stream(self, missing_names: set):
        
        # Abgleich der Pfad-Dateien mit verarbeiteten Dateien 
        chosen_doc_name = missing_names.pop() 
        # Instanzvariable nehmen, damit _validate_confidence() sich einfach per self die Variable ziehen kann. 
        

        # Hier wird der absolute Pfad der missing_names - files geholt und schließlich ein Element ausgewählt.
        file_path = self.PATH_MAP[chosen_doc_name]
        

        # =========================================================================================================================
        # Versuchen die Datei zu öffnen, daher eine try-except geschwungen und im except wird die timeout-Funktion aufgerufen
        # =========================================================================================================================

        permission_granted = False
        counter = 0
        max_retries = 50
        while not permission_granted:
            
            try:
                
                # Datei über Pathlib.read_bytes()-Funktion in den RAM laden, ohne sie zu öffnen.
                file_bytes = Path(file_path).read_bytes()
                permission_granted = True           
                
            except PermissionError:
        
                # Timeout setzen 100 ms warten
                WaitService.time_out(timeout_seconds=0.1)

                counter += 1

                if counter == max_retries:

                    # Hier möglicherweise einen neuen CustomError schreiben, der ausschließlich für ein mit Errno13 (PermissionError) zusammenhängt und IM processing_service abgefangen wird.
                    raise C_Exceptions.PDFProcessingError(
                        message="Datei dauerhaft blockiert und kann nicht verarbeitet werden.",
                        file_name=chosen_doc_name
                    )
                    # TODO
                        # Hier muss ein Logging noch stattfinden. 

        
        # Fitz öffnet einen Stream auf die Bytes im RAM
        doc = fitz.open(stream = file_bytes, filetype="pdf")
        

        # Hier ist doc ein über fitz geöffneter byte-stream im RAM und wird als solcher zurückgegeben.
        return doc, chosen_doc_name, missing_names


    # Im RAM gedrehtes Dokument kann direkt weiter verarbeitet werden. 
    def convert_to_png_list(self, doc, chosen_doc_name):
        
        images_list = []
        for page in doc:
            pix = page.get_pixmap(dpi=200)
            img_data = pix.tobytes("png")
            images_list.append(img_data)
        
        if not images_list:
            raise C_Exceptions.PDFProcessingError(message = "Fehler beim Umwandeln der PDF zu JPG!", file_name = chosen_doc_name)

        return images_list




    def first_page_to_png(self, doc):
        
        # Erste Seite aus dem Document ziehen. 
        page = doc[0]

        # Mathematische Beschreibung der Seite wird über die pixmap gerastert
        pix = page.get_pixmap(dpi = 200, matrix = fitz.Identity)
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)


        return img


        # ===========================================================================================================
        # Funktionsaufrufe zum Checken und Validieren der Winkel des Dokuments
        # ===========================================================================================================

        angle_tesseract, confidence_tesseract = self._angle_and_confidence(doc=doc)                                                         # Tesseract gibt aus, wie der angle des PDF-Files sich gerade verhält und wie confident Tesseract ist. 
        final_angle = self._validate_confidence(doc, confidence_tesseract = confidence_tesseract, angle_tesseract = angle_tesseract)        # Hier wird die Confidence validiert.
        print(final_angle)

        
        # Wenn der Winkel angepasst werden muss, wird hier die Datei gespeichert.
        if final_angle is None:
            
            raise C_Exceptions.PDFProcessingError(message= "Der Winkel konnte nicht ermittelt werden. - Bitte manuell drehen.", file_name = chosen_pdf_name)
        


        elif final_angle > 0:
            doc = self._rotate_pdf(doc, final_angle)     

    def save_pdf_doc(self, doc, chosen_doc_name):  
       
        # Nochmal den Pfad des behandelnden Dokuments bekommen. 
        file_path = self.PATH_MAP[chosen_doc_name]

        # Doc speichern im file_path ohne Konkflikt, da die Datei im RAM geöffnet und bearbeitet wurde. 
        doc.save(file_path, garbage=3)                                                                                                  # Die Rotation der jeweiligen Datei

        # TODO 
            # Hier Logging einfügen, dass das Dokument gespeichert wurde. 
        return 


        images_list = []
        for seite in doc:
            pix = seite.get_pixmap(dpi=200)
            img_data = pix.tobytes("jpg")
            images_list.append(img_data)

        doc.close()

        


        return images_list, chosen_pdf_name, missing_names



    # hier werden 2 sets abgeglichen (db_names und file_names)    
    def check_with_db(self, db_names):
        
        # Die Instanzvariable PATH_MAP wird bei jedem Checkabruf erneuert. 
        self.PATH_MAP = {pdf.name : pdf.absolute() for pdf in self.SCAN_PATH.glob("*.pdf")}
        
        # Abfangen eines Fehlers, damit es nicht zum Crash führt. 
        if not self.PATH_MAP:
            raise FileNotFoundError("Es liegt keine PDF im Verzeichnis!")
        

        # Erstellen eines Sets mit den jeweiligen Keys (den Dateinamen)     
        file_names = set(self.PATH_MAP.keys())

        missing_names = file_names - db_names     

        
        return missing_names
    




    # Funktion zum Drehen der PDF basierend auf dem Winkel. 
    def rotate_pdf(self, doc, current_rotation):
        
        for page in doc:

            final_rotation = (360 - current_rotation) % 360
            page.set_rotation(final_rotation)

        return doc