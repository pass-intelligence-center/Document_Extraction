import encoder



class Process_All():
    def __init__(self, SCAN_PATH, ALLOWED_CONFIDENCE, DB, LLM_Client, PDF_Handler):
        # Umgebungsvariablen übergeben und in der Klasse als Instanzvariable setzen
        self.SCAN_PATH = SCAN_PATH
        self.ALLOWED_CONFIDENCE = ALLOWED_CONFIDENCE
        
        # Objekte übergeben (Abhängigkeiten) und als Instanzvariable setzen
        self.DB = DB
        self.LLM_Client = LLM_Client
        self.PDF_Handler = PDF_Handler

    
    def _deamon_activity(self):

        return



    
    def start_activity(self):

        # Es wird ein Set geholt mit ALLEN Namen in der Datenbank
        db_names = self.DB.get_all_filenames()


        # Das Objekt PDF_Handler wird erstellt
        PDF_Handler = PDF_Handler(SCAN_PATH = self.SCAN_PATH, db_names = db_names, allowed_confidence = self.ALLOWED_CONFIDENCE, LLM_Client = self.LLM_Client)


        # Name der ausgewählten PDF sowie eine Liste an JPG-Bildern (aus dem urspr. PDF) werden geholt.
        images_list, chosen_pdf_name = PDF_Handler.pdf_to_ram_bytes()


        if not images_list:
            # TODO:
                # Hier eine Logik für abgebrochene Dateien überlegen und implementieren
            pass
        
        
        # Eine Liste mit allen kodierten Bildern wird geholt, chosen_pdf_name wird hier als file_name-attribut übergeben, um im Falle eines Fehlers den passenden Dateinamen zu haben!
        b64_string_list = encoder.encode_image(images_list = images_list, file_name = chosen_pdf_name)



        # Die Antwort des LLMs wird auf Basis der geholten Liste generiert
        response = self.LLM_Client.send_image_to_llm_for_read_out(b64_string_list = b64_string_list, temperature = 0)       


        print(f"ausgewählte PDF: {chosen_pdf_name}")
        print(response)
        

        # verarbeitetes File wird in DB eingetragen. 
        self.DB.insert_file(chosen_pdf_name)
