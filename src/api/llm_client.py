from pydantic import BaseModel, Field
from typing import List, Optional
import os
from openai import OpenAI
import httpx



# Wir definieren exakt, wie eine Position aussehen MUSS
class DeliveryItem(BaseModel):
    # Die Felder, die dein Chef genannt hat
    ItemNo: str = Field(description="Artikelnummer")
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



# Eine Liste dieser Objekte
class DeliveryResponse(BaseModel):
    positions: List[DeliveryItem]



def send_image_to_llm(b64_string_list: List[str]):

    client = OpenAI(
        api_key=os.getenv("OPENAI_API_KEY", "./Lieferscheine_auslesen/.env"),
        timeout=60.0,
        max_retries=3)
    
    if not client:
        raise Exception("Fehler beim Laden des API-Keys.")
    

    # Vorbereiten des User-Prompts
    # TODO 
    # Das könnte ein möglicher Zusatz für den Prompt sein. "Das Dokument kann eine leichte Schräglage aufweisen. Bitte richte deinen Fokus auf die semantische Struktur der Tabellenzeilen, um die Daten präzise zu extrahieren."
    user_content = [{"type": "text", "text": "Extrahiere die Daten aus diesen Bildern (es können mehrere Seiten eines Belegs sein)."}]
    
    # Hier wird jedes Bild aus der b64_string_list genommen und an den user_content angehangen. 
    for b64_sting in b64_string_list:
        user_content.append({
            "type": "image_url",
            "image_url": {"url": f"data:image/jpeg;base64,{b64_sting}"}
        })

    # Hier der eigentliche Modellaufruf, per API
    response = client.beta.chat.completions.parse(
        model="gpt-4o",
        temperature = 0,
        messages=[
            {
                "role": "system", 
                "content": (
                    "Du bist ein spezialisierter OCR-Extraktor für ERP-Systeme. "
                    "Deine Aufgabe ist es, Daten aus Lieferscheinen zu extrahieren und sie strikt auf die Zielstruktur zu mappen.:\n\n"
                    
                    "### EXTRAKTIONS-LOGIK (Spalten-Mapping)"
                    "1. ItemNo: Die Artikelnummer. Dabei handelt es sich immer um unsere interne, bspw. zu finden unter: 'Customer Article Number' / 'Customer Part Number'. - Sie ist IMMER 5 Stellig! Es gibt eine AUSNAHME: Es gibt einen zweisteligen Suffix direkt hinter der fünfstelligen Nummer. ('W4', W2', 'W1', 'MX', 'CN', 'PB', 'SK'). Alles was unter der Rubrik PACKAGING steht ist VOLLKOMMEN ZU IGNORIEREN!\n"
                    "2. DelivDate: Das Wareneingangsdatum im Format DD.MM.YYYY.\n"
                    "3. Quantity: Die gelieferte Gesamtmenge DES ARTIKES als Zahl (float). Hierbei ist der Wert Quantity auszulesen, nach der Zahl steht häufig 'PCE' für Pieces. 'Gross' / 'Net Weight in KG' sind nicht zu beachten und bilden nicht die Quantity ab!\n"
                    "4. ChangeStatus: Hier MUSS die Lieferscheinnummer eingetragen werden.\n"
                    "5. OrderNo: Die Bestellnummer (12345) oder mit dem Suffix 'BE'.\n"
                    "6. ExtBatchNo: Die Chargennummer (Batch), falls auf dem Beleg vorhanden.\n"
                    "7. ReleaseFlag: Setze diesen Wert für jede Position IMMER auf 9.\n"
                    "8. Status: Setze diesen Wert für jede Position IMMER auf 0.\n"
                    
                    "### WEITERE FELDER (Optional):"
                     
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