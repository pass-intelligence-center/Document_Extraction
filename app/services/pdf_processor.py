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





class PDF_Handler():
    def __init__(self, SCAN_PATH, ALLOWED_CONFIDENCE : float, llm_calls):
        
        self.SCAN_PATH = SCAN_PATH

        # Ein Dictionary wird erstellt, um die Dateinamen mit dem absoluten Pfad zu "verknüpfen" (wird ).
        self.PATH_MAP = {}
        
        self.ALLOWED_CONFIDENCE = ALLOWED_CONFIDENCE
        
           
        self.temperature = 0.0
        self.llm_calls = llm_calls
        self.chosen_pdf_name = str
        


        
    def pdf_to_ram_bytes(self, missing_names: set):
        
        # Abgleich der Pfad-Dateien mit verarbeiteten Dateien 
        chosen_pdf_name = missing_names.pop() 
        # Instanzvariable nehmen, damit _validate_confidence() sich einfach per self die Variable ziehen kann. 
        self.chosen_pdf_name = chosen_pdf_name 
        
        # Hier gibt es explizit KEINEN KeyError (leeres Set), da pdf_to_ram_bytes
        

        # Hier wird der absolute Pfad der missing_names - files geholt und schließlich ein Element ausgewählt.
        file_path = self.PATH_MAP[chosen_pdf_name]
        

        # =========================================================================================================================
        # Versuchen die Datei zu öffnen, daher eine try-except geschwungen und im except wird die timeout-Funktion aufgerufen
        # =========================================================================================================================

        permission_granted = False
        max_counter = 0
        max_retries = 50
        while not permission_granted:
            
            try:
                
                # Datei über Pathlib.read_bytes()-Funktion in den RAM laden, ohne sie zu öffnen.
                file_bytes = Path(file_path).read_bytes()
                permission_granted = True           
                
            except PermissionError as e:
        
                # Timeout setzen 100 ms warten
                WaitService.time_out(timeout_seconds=0.1)

                max_counter += 1

                if max_counter == max_retries:

                    # Hier möglicherweise einen neuen CustomError schreiben, der ausschließlich für ein mit Errno13 (PermissionError) zusammenhängt und IM processing_service abgefangen wird.
                    raise C_Exceptions.PDFProcessingError(
                        message="Datei dauerhaft blockiert und kann nicht verarbeitet werden.",
                        file_name=chosen_pdf_name
                    )
                    # TODO
                        # Hier muss ein Logging noch stattfinden. 

                


            


        
        # Fitz öffnet einen Stream auf die Bytes im RAM
        doc = fitz.open(stream = file_bytes, filetype="pdf")
        
        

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
       
            # Doc speichern im file_path ohne Konkflikt, da die Datei im RAM geöffnet und bearbeitet wurde. 
            doc.save(file_path, garbage=3)                                                                                                  # Die Rotation der jeweiligen Datei




        images_list = []
        for seite in doc:
            pix = seite.get_pixmap(dpi=200)
            img_data = pix.tobytes("jpg")
            images_list.append(img_data)

        doc.close()

        if not images_list:
            raise C_Exceptions.PDFProcessingError(message = "Fehler beim Umwandeln der PDF zu JPG!", file_name = chosen_pdf_name)


        return images_list, chosen_pdf_name, missing_names



    # hier werden 2 sets abgeglichen (db_names und file_names)    
    def check_with_db(self, db_names):
        
        self.PATH_MAP = {pdf.name : pdf.absolute() for pdf in self.SCAN_PATH.glob("*.pdf")}
        
        # Abfangen eines Fehlers, damit es nicht zum Crash führt. 
        if not self.PATH_MAP:
            raise FileNotFoundError("Es liegt keine PDF im Verzeichnis!")
        

        # Erstellen eines Sets mit den jeweiligen Keys (den Dateinamen)     
        file_names = set(self.PATH_MAP.keys())

        missing_names = file_names - db_names     

        
        return missing_names
    


    # Funktion wird von der pdf_to_ram_bytes() aufgerufen und checkt über Tesseract und LLM-Call, ob in der korrekten shape. 
    def _angle_and_confidence(self, doc):

               
        # Nur die erste Seite wird für OSD gecheckt. 
        seite = doc[0]
        pix = seite.get_pixmap(dpi=200)
        img_data = pix.tobytes("jpg")
        
        


        # in ein PIL-Image umwandeln (Tesseract benötigt das)
        img = Image.open(io.BytesIO(img_data))
        
        if platform.system() == "Windows":
            pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
        
        try:
            # Tesseract OSD aufrufen
            osd = pytesseract.image_to_osd(img)

            # Werte aus dem String extrahieren. 
            osd_data = {}

            for line in osd.split('\n'):                                # jede Zeile wird gleich behandelt.
                if ':' in line:                                         # Sicherstellen, dass nur Zeile genommen werden, die ein ':' beinhalten (also eine MAP)
                    key, value = line.split(':')                        # Zeile wird am Doppelpunkt gesplitted. 
                    osd_data[key.strip().lower()] = value.strip()       # Hier werden etwaige Leerzeichen ! AM ANFANG / AM ENDE ! / Zeileneinrücke entfernt. - lower() sorgt dafür, dass case not matters.


            # wir ziehen uns die Values zum jeweiligen key aus dem Dict 'osd_data'
            raw_angle = osd_data.get('orientation degrees')
            raw_confidence = osd_data.get('orientation confidence')
            

            # Falls einer der Werte None ist, wird ein ValueError geworfen
            if raw_angle is None or raw_confidence is None:
                raise ValueError("Tesseract konnte keine Orientierung finden.")
            

            # Werte werden Hier typisiert und später zurückgegeben.
            angle_tesseract = int(raw_angle)
            confidence_tesseract = float(raw_confidence)


            return angle_tesseract, confidence_tesseract
        
        except Exception as e:
            # TODO Hier Logging einfügen, dass Tesseract keine Orientierung finden konnte. 
            return 0, 0.0
    
    


    def _validate_confidence(self, doc, confidence_tesseract, angle_tesseract):

        if confidence_tesseract > self.ALLOWED_CONFIDENCE:
            # TODO
                # Hier muss ein Logging stattfinden mit dem tatsächlichen Confidence Score, Dateinamen
            return angle_tesseract
        

        if confidence_tesseract <= self.ALLOWED_CONFIDENCE:
            # Aus Praktikabilitätsgründen wird die Logik mit Listen beibehalten. 
            
            image_list = []
            seite = doc[0]
            pix = seite.get_pixmap(dpi=100)
            img_data = pix.tobytes("jpg")
            image_list.append(img_data)

            # Call des LLMs bei Temp = 0
            b64_string_list = encoder.encode_image(image_list, self.chosen_pdf_name)

            if confidence_tesseract > 5.0:

                angle_llm = self.llm_calls.send_image_to_llm_for_angle_verification(b64_string_list=b64_string_list, temperature = self.temperature)
                
                # Wenn beide übereinstimmen, dann wird der Winkel zurückgegeben
                if angle_tesseract == angle_llm:
                    return angle_tesseract
                
                

                # Falls beide nicht übereinstimmen, erfolgen zwei separate LLM-Calls mit erhöhter Temperature. 
                if angle_tesseract != angle_llm:
                    
                    # Hier wird die Temmperatur auf 0.5 angehoben, um mehr Varianz zu ermöglichen und so zu erzwingen, dass das Modell sich "sicher" sein muss.  
                    self.temperature = 0

                    angle_llm1 = self.llm_calls.send_image_to_llm_for_angle_verification(b64_string_list=b64_string_list, temperature = self.temperature)
                    angle_llm2 = self.llm_calls.send_image_to_llm_for_angle_verification(b64_string_list=b64_string_list, temperature = self.temperature)


                    # Hier ist alles gut und es kann mit diesem Winkel weiter gearbeitet werden. 
                    if angle_llm1 == angle_llm2:
                        # TODO Logging einfügen
                        return angle_llm1
                    
                    
                    # Hier wird None zurückgegeben, da es keine Übereinstimmung zwischen zwei unabhängigen LLM_Calls gibt. 
                    if angle_llm1 != angle_llm2:
                        # TODO Logging einfügen
                        return None         


            
            # ===========================================================================================================
            # Wird ausgeführt, falls Tesserect eine Exception wirft, oder grundsätzlich die Confidence < 5 ist. 
            # ===========================================================================================================

            else: 
                self.temperature = 0.0

                angle_llm1 = self.llm_calls.send_image_to_llm_for_angle_verification(b64_string_list=b64_string_list, temperature = self.temperature)
                angle_llm2 = self.llm_calls.send_image_to_llm_for_angle_verification(b64_string_list=b64_string_list, temperature = self.temperature)


                # Hier ist alles gut und es kann mit diesem Winkel weiter gearbeitet werden. 
                if angle_llm1 == angle_llm2:
                    # TODO Logging einfügen
                    return angle_llm1
                    
                    
                # Hier wird None zurückgegeben, da es keine Übereinstimmung zwischen zwei unabhängigen LLM_Calls gibt. 
                if angle_llm1 != angle_llm2:
                    # TODO Logging einfügen
                    return None         



    # Funktion zum Drehen der PDF basierend auf dem Winkel. 
    def _rotate_pdf(self, doc, final_angle):
        
        for page in doc:

            final_rotation = (page.rotation + (360 - final_angle)) % 360
            page.set_rotation(final_rotation)

        return doc