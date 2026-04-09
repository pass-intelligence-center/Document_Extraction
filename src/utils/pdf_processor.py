import fitz
import os
from pathlib import Path
from PIL import Image
import pytesseract
import io





class PDF_Handler():
    def __init__(self, SCAN_PATH, db_names : set, allowed_confidence : float):
        
        self.SCAN_PATH = SCAN_PATH

        # Ein Dictionary wird erstellt, um die Dateinamen mit dem absoluten Pfad zu "verknüpfen". 
        self.PATH_MAP = {pdf.name : pdf.absolute() for pdf in self.SCAN_PATH.glob("*.pdf")}

        
        if not self.PATH_MAP:
            raise FileNotFoundError("Es liegt keine PDF im Verzeichnis!")
        
        self.allowed_confidence = allowed_confidence
        
        # Erstellen eines Sets mit den jeweiligen Keys (den Dateinamen)
        self.file_names = set(self.PATH_MAP.keys())
        self.db_names = db_names
        self.llm_model = 'gpt-4o-mini'


        
    def pdf_to_ram_bytes(self):
        
        # Abgleich der Pfad-Dateien mit verarbeiteten Dateien 
        missing_names = self._check_with_db()


        # TODO 
        # Hier muss noch ein sauberes Handling der Exception rein, damit das Programm nicht crashed.
        if not missing_names:
            raise Exception("Es wurden bereits alle PDFs verarbeitet.")

        
        # Hier wird der absolute Pfad der missing_names - files geholt und schließlich ein Element ausgewählt.
        files_to_process = [self.PATH_MAP[key] for key in missing_names]
        
        # 1. Doc aus dem set wird gezogen. - Doc ist hier ein Pfad! 
        file_path = files_to_process[0]

        # Tesseract gibt aus, wie die Rotation des PDF-Files sich gerade verhält und wie konfident tesseract ist. 
        angle, confidence = self._rotation_and_confidence(file_path)
        
        
        # Hier wird die Confidence validiert. 
        self._validate_confidence(confidence, angle)



        # Die Rotation der jeweiligen Datei
        self._rotate_pdf(file_path, angle)


        # Dateinamen ziehen für spätere DB-Eintrag
        chosen_pdf_name = file_path.name

        # Pfad wird geöffnet. - Hier wird Doc zu einem tatsächlichen Dokument. 
        doc = fitz.open(file_path)        
        

        images_list = []


        for seite in doc:
            pix = seite.get_pixmap(dpi=300)
            img_data = pix.tobytes("jpg")
            images_list.append(img_data)

        doc.close()

        if not images_list:
            raise Exception("Fehler beim Umwandeln der PDF zu JPG.")


        return images_list, chosen_pdf_name



    # hier werden 2 sets abgeglichen (db_names und self.file_names)    
    def _check_with_db(self):

        missing_names = self.file_names - self.db_names

        return missing_names
    


    # Funktion wird von der pdf_to_ram_bytes() aufgerufen und checkt über Tesseract und LLM-Call, ob in der korrekten shape. 
    def _angle_and_confidence(self, file_path):

        doc = fitz.open(file_path)
        
        
        # Nur die erste Seite wird für OSD gecheckt. 
        seite = doc[0]
        pix = seite.get_pixmap(dpi=75)
        img_data = pix.tobytes("jpg")
        
        doc.close()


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
        angle = int(raw_angle)
        confidence = float(raw_confidence)


        return angle, confidence
    
    


    def _validate_confidence(self, confidence, angle):

        if confidence > self.allowed_confidence:
            # TODO
                # Hier muss ein Logging stattfinden mit dem tatsächlichen Confidence Score, Dateinamen
            return
        

        if confidence <= self.allowed_confidence:
            pass
        # TODO
            # Hier muss eine Logikabfolge reingeschrieben werden falls die Tesseract-Confidence die Schwelle unterschreitet
            # LLM-Call (gpt-4o-mini). wenn der angle mit tesseract übereinstimmt: return
                # Falls Diskrepanz: 2 Separate LLM-Calls mit Temperature >= 0.5. Um dem wirklich Sicherheit seitens des Modells zu erzwingen. 
                    # Falls Diskrepanz weiterhin besteht: break. - Logging der Datei mit verweis: Menschliches Einpflegen notwendig. 
            




    # Funktion zum Drehen der PDF basierend auf dem Winkel. 
    def _rotate_pdf(self, file_path, angle):
        doc = fitz.open(file_path)

        for page in doc:

            final_rotation = (page.rotation + (360 - angle)) % 360
            page.set_rotation(final_rotation)

        
        doc.save(file_path)
        doc.close()