import fitz
import os
from pathlib import Path
from PIL import Image
import pytesseract
import io
from api import llm_client
from core import encoder





class PDF_Handler():
    def __init__(self, SCAN_PATH, db_names : set, allowed_confidence : float, LLM_Calls):
        
        self.SCAN_PATH = SCAN_PATH

        # Ein Dictionary wird erstellt, um die Dateinamen mit dem absoluten Pfad zu "verknüpfen". 
        self.PATH_MAP = {pdf.name : pdf.absolute() for pdf in self.SCAN_PATH.glob("*.pdf")}

        
        if not self.PATH_MAP:
            raise FileNotFoundError("Es liegt keine PDF im Verzeichnis!")
        
        self.allowed_confidence = allowed_confidence
        
        # Erstellen eines Sets mit den jeweiligen Keys (den Dateinamen)
        self.file_names = set(self.PATH_MAP.keys())
        self.db_names = db_names
        
        
        # Benötigte AI - Pipeline
        self.Open_AI_Model = 'gpt-4o-mini'
        self.temperature = 0.0
        self.LLM_Calls = LLM_Calls
        


        
    def pdf_to_ram_bytes(self):
        
        # Abgleich der Pfad-Dateien mit verarbeiteten Dateien 
        missing_names = self._check_with_db()


        # TODO 
        # Hier muss noch ein sauberes Handling der Exception rein, damit das Programm nicht crashed.
        if not missing_names:
            raise Exception("Es wurden bereits alle PDFs verarbeitet.")

        
        # Hier wird der absolute Pfad der missing_names - files geholt und schließlich ein Element ausgewählt.
        files_to_process = [self.PATH_MAP[key] for key in missing_names]
        
        # Pfad aus der List und wird mit Pathlib in den RAM geladen. 
        file_path = files_to_process[0]
        file_bytes = Path(file_path).read_bytes()           # Datei über Pathlib.read_bytes()-Funktion in den RAM laden, ohne sie zu öffnen.
        # Fitz öffnet einen Stream auf die Bytes im RAM
        doc = fitz.open(stream = file_bytes, filetype="pdf")
        chosen_pdf_name = file_path.name                    # Dateinamen ziehen für späteren DB-Eintrag

        

        # ===========================================================================================================
        # Funktionsaufrufe zum Checken und Validieren der Winkel des Dokuments
        # ===========================================================================================================

        angle_tesseract, confidence_tesseract = self._angle_and_confidence(file_path)                               # Tesseract gibt aus, wie der angle des PDF-Files sich gerade verhält und wie confident Tesseract ist. 
        final_angle = self._validate_confidence(doc, confidence_tesseract, angle_tesseract)                         # Hier wird die Confidence validiert.
        doc = self._rotate_pdf(doc, final_angle)                                                                    # Die Rotation der jeweiligen Datei


        # Doc speichern im file_path ohne Konkflikt, da die Datei im RAM geöffnet und bearbeitet wurde. 
        doc.save(file_path, garbage=3)



        images_list = []
        for seite in doc:
            pix = seite.get_pixmap(dpi=300)
            img_data = pix.tobytes("jpg")
            images_list.append(img_data)

        doc.close()

        if not images_list:
            raise Exception("Fehler beim Umwandeln der PDF zu JPG.")


        return images_list, chosen_pdf_name



    # hier werden 2 sets abgeglichen (db_names und file_names)    
    def _check_with_db(self):

        missing_names = self.file_names - self.db_names

        return missing_names
    


    # Funktion wird von der pdf_to_ram_bytes() aufgerufen und checkt über Tesseract und LLM-Call, ob in der korrekten shape. 
    def _angle_and_confidence(self, doc):

               
        # Nur die erste Seite wird für OSD gecheckt. 
        seite = doc[0]
        pix = seite.get_pixmap(dpi=75)
        img_data = pix.tobytes("jpg")
        
        


        # in ein PIL-Image umwandeln (Tesseract benötigt das)
        img = Image.open(io.BytesIO(img_data))
        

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
    
    


    def _validate_confidence(self, doc, confidence_tesseract, angle_tesseract):

        if confidence_tesseract > self.allowed_confidence:
            # TODO
                # Hier muss ein Logging stattfinden mit dem tatsächlichen Confidence Score, Dateinamen
            return angle_tesseract
        

        if confidence_tesseract <= self.allowed_confidence:
            # Aus Praktikabilitätsgründen wird die Logik mit Listen beibehalten. 
            image_list = []
            seite = doc[0]
            pix = seite.get_pixmap(dpi=75)
            img_data = pix.tobytes("jpg")
            image_list.append.append(img_data)

            # Call dess LLMs bei Temp = 0
            b64_string_list = encoder.encode_image(image_list)
            angle_llm = self.LLM_Calls.send_image_to_llm_for_angle_verification(b64_string_list=b64_string_list, model = self.Open_AI_Model, temperature = self.temperature)
            
            # Wenn beide übereinstimmen, dann wird der Winkel zurückgegeben
            if angle_tesseract == angle_llm:
                return angle_tesseract
            
            

            # Falls beide nicht übereinstimmen, erfolgen zwei separate LLM-Calls mit erhöhter Temperature. 
            if angle_tesseract != angle_llm:
                
                # Hier wird die Temmperatur auf 0.5 angehoben, um mehr Varianz zu ermöglichen und so zu erzwingen, dass das Modell sich "sicher" sein muss.  
                self.temperature = 0.5

                angle_llm1 = self.LLM_Calls.send_image_to_llm_for_angle_verification(b64_string_list=b64_string_list, model = self.Open_AI_Model, temperature = self.temperature)
                angle_llm2 = self.LLM_Calls.send_image_to_llm_for_angle_verification(b64_string_list=b64_string_list, model = self.Open_AI_Model, temperature = self.temperature)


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