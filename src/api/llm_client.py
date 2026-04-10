from pydantic import BaseModel, Field
from typing import List, Optional, Literal
import os
from openai import OpenAI




# Wir definieren exakt, wie eine Position aussehen MUSS
class DeliveryItem(BaseModel):
    # Die Felder, die dein Chef genannt hat
    ItemNo: str = Field(description="5-stellige Artikelnummer, ggf. mit 2-stelligem Suffix (z.B. 12345SK)")
    DelivDate: Optional[str] = Field(None, description="Wareneingangsdatum DD.MM.YYYY")
    Quantity: float = Field(description="Gelieferte Menge")
    ChangeStatus: str = Field(description="Lieferscheinnummer")
    OrderNo: Optional[str] = Field(None, description="Bestellnummer")
    ExtBatchNo: Optional[str] = Field(None, description="Charge")
    
    # Fixwerte vom Chef (wie Konstanten in deinem Kernel)
    ReleaseFlag: int = Field(default=9)
    Status: int = Field(default=0)
    
    # Deine internen Zusatzfelder
    DbRec_User_Text1: Optional[str] = None
    DbRec_User_Text2: Optional[str] = None



class AngleVerification(BaseModel):
    reasoning: str = Field(description="Sehr kurze Analyse der Buchstabenausrichtung im GEDRUCKTEN Text (max. 20 Wörter)")
    angle: Literal[0, 90, 180, 270] = Field(description="Der festgestellte Drehwinkel")



# Eine Liste dieser Objekte
class DeliveryResponse(BaseModel):
    positions: List[DeliveryItem]




class LLM_Calls():
    def __init__(self):
        self.API_KEY = os.getenv("OPENAI_API_KEY")     # ./Lieferscheine_auslesen/.env      - Falls es nciht über die .env funktioniert. 

        # Validierung: Wenn der Key None oder ein leerer String ist. 
        if not self.API_KEY:
            raise ValueError("API-KEY konnte nicht geladen werden. Prüfe die .env-Datei.")
        
        self.client = OpenAI(
            api_key = self.API_KEY,
            timeout=60.0,
            max_retries=3)



    def send_image_to_llm_for_read_out(self, b64_string_list: List[str], model : str, temperature: float):

        client = self.client

        # Vorbereiten des User-Prompts      
        user_content = [{"type": "text", "text": "Extrahiere die Daten aus diesen Bildern (es können mehrere Seiten eines Belegs sein).\n"}]
        
        # Hier wird jedes Bild aus der b64_string_list genommen und an den user_content angehangen. 
        for b64_string in b64_string_list:
            user_content.append({
                "type": "image_url",
                "image_url": {"url": f"data:image/jpeg;base64,{b64_string}"}
            })

        # Hier der eigentliche Modellaufruf, per API
        response = client.beta.chat.completions.parse(
            model=model,
            temperature = temperature,
            messages=[
                {
                    "role": "system", 
                    "content": (
                        "Du bist ein spezialisierter OCR-Extraktor für ERP-Systeme.\n"
                        "Deine Aufgabe ist es, Daten aus Lieferscheinen zu extrahieren und sie strikt auf die Zielstruktur zu mappen.:\n"
                        "Das Dokument kann eine leichte Schräglage aufweisen. Bitte richte deinen Fokus auf die semantische Struktur der Tabellenzeilen, um die Daten präzise zu extrahieren.\n\n"
                        
                        "### EXTRAKTIONS-LOGIK (Spalten-Mapping)"
                        "1. ItemNo: Die Artikelnummer. Dabei handelt es sich immer um unsere interne, bspw. zu finden unter: 'Customer Article Number' / 'Customer Part Number'. - Sie ist IMMER 5 Stellig! Es gibt eine AUSNAHME: Es gibt einen zweisteligen Suffix direkt hinter der fünfstelligen Nummer. ('W4', W2', 'W1', 'MX', 'CN', 'PB', 'SK'). Alles was unter der Rubrik PACKAGING steht ist VOLLKOMMEN ZU IGNORIEREN!\n"
                        "2. DelivDate: Das Wareneingangsdatum im Format DD.MM.YYYY.\n"
                        "3. Quantity: Die gelieferte Gesamtmenge DES ARTIKES als Zahl (float). Hierbei ist der Wert Quantity auszulesen, nach der Zahl steht häufig 'PCE' für Pieces. 'Gross' / 'Net Weight in KG' sind nicht zu beachten und bilden nicht die Quantity ab!\n"
                        "4. ChangeStatus: Hier MUSS die Lieferscheinnummer eingetragen werden.\n"
                        "5. OrderNo: Die Bestellnummer (12345) oder mit dem Suffix 'BE'.\n"
                        "6. ExtBatchNo: Die Chargennummer (Batch), falls auf dem Beleg vorhanden.\n"
                        "7. ReleaseFlag: Setze diesen Wert für jede Position IMMER auf 9.\n"
                        "8. Status: Setze diesen Wert für jede Position IMMER auf 0.\n\n"
                        
                        "### Regeln:"  
                        "- Erstelle für JEDE physische Position auf dem Beleg ein eigenes Objekt in der Liste.\n"
                        "- Wenn ein Wert absolut nicht findbar ist, verwende 'null' (bzw. None), außer bei 'ReleaseFlag' und 'Status'.\n"
                        "- Falls sich ein Lieferschein über mehrere Bilder erstreckt, fasse alle Positionen in einer gemeinsamen Liste zusammen.\n"
                        "- Antworte ausschließlich im validen JSON-Format basierend auf dem Schema."
                    )
                },
                {
                    "role": "user",
                    "content": user_content
                }
            ],
            response_format=DeliveryResponse, # <--- DAS ist die Magie
        )
        return response.choices[0].message.parsed



    # Methode zur Winkelverifizierung
    def send_image_to_llm_for_angle_verification(self, b64_string_list: List[str], model: str, temperature: float):
        client = self.client

        user_content = [{"type": "text", "text": "Erkenne in welchem Drehwinkel sich das JPG befindet.\n"}]

        for b64_string in b64_string_list:
            user_content.append({
                "type": "image_url",
                "image_url": {"url": f"data:image/jpeg;base64,{b64_string}"}
            })
        
        
        response = client.beta.chat.completions.parse(
            model=model,
            temperature=temperature,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Du bist ein spezialisierter Winkelextraktor für JPGs.\n"
                        "Deine Aufgabe ist es, herauszufinden, in welchem Drehwinkel sich das Bild aktuell befindet.\n"
                        "Das Bild kann scanbedingt eine leichte Schieflage aufweisen, dein Fokus soll aber auf vier Winkel liegen.\n\n"

                        "### Winkelaufteilung\n"
                        "Es gibt vier Winkel:\n"
                        "1. 0 Grad\n"
                        "2. 90 Grad\n"
                        "3. 180 Grad\n"
                        "4. 270 Grad\n"

                        "### Regeln"
                        "Erstelle für den aktuellen Winkel ein eigenes Objekt\n"
                        "Antworte auschließlich im validen JSON Format.\n"
                    )
                },
                {
                    "role": "user",
                    "content": user_content
                }
            ],
            response_format=AngleVerification,
        )

        return response.choices[0].message.parsed.angle
        


