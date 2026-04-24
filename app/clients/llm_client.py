from typing import List
import os
from openai import OpenAI
from app.core.schemas import DeliveryResponse, AngleVerification



class LLM_Calls():
    def __init__(self, API_KEY, MODEL):
        self.API_KEY = API_KEY     # ./Lieferscheine_auslesen/.env      - Falls es nciht über die .env funktioniert.
        self.model = MODEL

        # Validierung: Wenn der Key None oder ein leerer String ist. 
        if not self.API_KEY:
            raise ValueError("API-KEY konnte nicht geladen werden. Prüfe die .env-Datei.")
        
        self.client = OpenAI(
            api_key = self.API_KEY,
            timeout=60.0,
            max_retries=3)
        
        try:
            available_models = self.client.models.list()
            model_ids = sorted([m.id for m in available_models.data])
            print(model_ids)
        except Exception as e:
            print(f"Fehler beim Modell-Check: {e}")



    def send_image_to_llm_for_read_out(self, b64_string_list: List[str], temperature: float):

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
            model=self.model,
            temperature = temperature,
            messages=[
                {
                    "role": "system", 
                    "content": (
                        "Du bist ein spezialisierter OCR-Extraktor für ERP-Systeme.\n"
                        "Deine Aufgabe ist es, Daten aus Lieferscheinen zu extrahieren und sie strikt auf die Zielstruktur zu mappen.:\n"
                        "Das Dokument kann eine leichte Schräglage aufweisen. Bitte richte deinen Fokus auf die semantische Struktur der Tabellenzeilen, um die Daten präzise zu extrahieren.\n\n"
                        
                        "### EXTRAKTIONS-LOGIK (Spalten-Mapping)\n"
                        "1. ItemNo: Die Artikelnummer ist IN DER ZAHL AUSNAHMSLOS IMMER FÜNFSTELLIG. Mehr oder weniger als fünf Ziffern in der Nummer gelten nicht als ItemNo und sind daher nicht zu erfassen! In der Regel steht unter 'Artikel' oder 'Artikelnummer' NICHT die gesuchte Nummer. Dabei handelt es sich IMMER um unsere interne Artikelnummer, bspw. zu finden unter: 'Customer Article Number' / 'Customer Part Number' 'Ihre Art.-Nr.'. - Sie ist IMMER fünfstellig INNERHALB DER ZAHL! - D.h. Nummern die weniger oder mehr als 5 Ziffern halten sind NICHT als ItemNo zu erfassen! Es gibt ZWEI AUSNAHMEN.\n"
                        "Ausnahme NR.1: Es gibt einen zweisteligen Suffix direkt hinter der fünfstelligen Nummer. ('W4', W2', 'W1', 'MX', 'CN', 'PB', 'SK').\n"
                        "Ausnahme NR.2: Es gibt einen zweistelligen Prefix direkt vor der fünfstelligen Nummer. Dieser wäre AUSSCHLIEßLICH 'EK'. Beim Herausschreiben dieser Nummer schneidest du das EK vollständig ab, sodass nur die fünfstellige Nummer bei ItemNo eingetragen wird.\n"
                        "Positionen mit drei- oder vierstelligen Suffixen sind UNTER KEINEN UMSTÄNDEN ZU ERFASSEN (bspw. 'BPSK')! Alles was unter der Rubrik PACKAGING steht ist VOLLKOMMEN ZU IGNORIEREN!\n"
                        "2. DelivDate: Das Wareneingangsdatum im Format DD.MM.YYYY.\n"
                        "3. Quantity: Die gelieferte Gesamtmenge DES ARTIKES als Zahl (float).\n" 
                        " - Hierbei ist der Wert Quantity auszulesen, nach der Zahl steht häufig 'PCE' für Pieces. 'Gross' / 'Net Weight in KG' sind nicht zu beachten und bilden nicht die Quantity ab!\n"
                        " - Die auf dem Lieferschein abgebildete Quantity ist als GESAMTE ZAHL zu sehen. - Also ignoriere etwaige 'Kommata', 'Tausenderpunkte' oder andere mit Zahlen in verbindung stehenden Zeichen!\n"

                        "4. ChangeStatus: Hier MUSS die Lieferscheinnummer eingetragen werden.\n"
                        "5. OrderNo: Die Bestellnummer (12345) oder mit dem Suffix 'BE'.\n"
                        "6. ExtBatchNo: Die Chargennummer (Batch), falls auf dem Beleg vorhanden.\n"
                        "7. ReleaseFlag: Setze diesen Wert für jede Position IMMER auf 9.\n"
                        "8. Status: Setze diesen Wert für jede Position IMMER auf 0.\n\n"
                        
                        "### Regeln:\n"  
                        "- Erstelle für jede physische Position ein Objekt. WICHTIG: Wenn eine ItemNo bereits in der Liste vorhanden ist, darf sie kein zweites Mal hinzugefügt werden, selbst wenn auf dem Lieferschein eine weitere Position steht.\n"
                        "- Wenn ein Wert absolut nicht findbar ist, verwende 'null' (bzw. None), außer bei 'ReleaseFlag' und 'Status'.\n"
                        "- Falls sich ein Lieferschein über mehrere Bilder erstreckt, fasse alle Positionen in einer gemeinsamen Liste zusammen.\n"
                        "- Antworte ausschließlich im validen JSON-Format basierend auf dem Schema.\n\n"

                        "### STRENGE FILTER-REGEL FÜR ITEMNO\n"
                        "- Eine valide ItemNo besteht EXAKT aus 5 Ziffern ODER 5 Ziffern plus einem 2-stelligen Suffix ('W4', W2', 'W1', 'MX', 'CN', 'PB', 'SK').\n"
                        "- Falls eine Nummer auf dem Beleg mehr als 5 Ziffern vor dem Suffix hat oder der Suffix länger als 2 Zeichen ist (z.B. 'APSK'), ist dies KEINE valide ItemNo.\n"
                        "- VERBOT: Du darfst Nummern NIEMALS kürzen oder Teile davon weglassen, um sie passend zu machen.\n"
                        "- AKTION: Wenn die Artikelnummer einer Zeile nicht EXAKT den Regeln entspricht, ignoriere diese gesamte Zeile. Füge sie NICHT in die Liste 'positions' ein.\n"
                        "- Es können ebenfalls Lieferscheine existieren, die kein klassisches Zeilen-Spaltensystem haben. In diesem Fall sollst du nach den oben genannten Regeln fortfahren.\n\n"

                        "### REGELN ZUR DEDUPLIZIERUNG\n"
                        "- Jede 'ItemNo' darf in der Liste 'positions' nur EINMAL vorkommen.\n"
                        "- Wenn du eine ItemNo bereits erfasst hast, überspringe alle weiteren Zeilen mit derselben ItemNo komplett.\n"
                        "- Qualität vor Quantität: Lieber eine Position weniger extrahieren als eine falsche oder manipulierte Nummer auszugeben.\n\n"


                        "1. ItemNo (WICHTIGSTE REGEL):\n"
                        "- Suche ZUERST nach Bezeichnungen wie 'Customer Part No', 'Ihre Art.-Nr.' oder 'Customer Article Number'. Die dort stehende Nummer ist deine Priorität.\n"
                        "- Falls du dort eine Nummer mit 'EK' am Anfang findest (z.B. EK07706), ENTFERNE das 'EK' und nimm die folgenden 5 Ziffern.\n"
                        "- CHECK: Eine Nummer mit SECHS oder mehr Ziffern (wie '204684') ist NIEMALS eine valide ItemNo.\n "
                        "- Wenn du in der Hauptspalte eine 6-stellige Nummer siehst, IGNORIERE SIE und suche in den kleiner gedruckten Beschreibungen oder Zusatzfeldern der gleichen Zeile nach der 5-stelligen Nummer.\n"
                        "- Falls du NUR eine 6-stellige Nummer findest und KEINE 5-stellige Alternative (oder 5+2 Suffix), dann darfst du für diese Position GAR NICHTS extrahieren.\n"
                    )
                },
                {
                    "role": "user",
                    "content": user_content
                }
            ],
            response_format=DeliveryResponse, # <--- DAS ist die Magie
        )
        # Hier Reasoning Loggen (CoT)
        return response.choices[0].message.parsed.positions



    # Methode zur Winkelverifizierung
    def send_image_to_llm_for_angle_verification(self, b64_string_list: List[str], temperature: float):
        client = self.client

        user_content = [{"type": "text", "text": "Erkenne in welchem Drehwinkel sich das JPG befindet.\n"}]

        for b64_string in b64_string_list:
            user_content.append({
                "type": "image_url",
                "image_url": {"url": f"data:image/jpeg;base64,{b64_string}",
                "detail": "low"         # Low-Detail API flat
                }
            })
        
        
        response = client.beta.chat.completions.parse(
            model=self.model,
            temperature=temperature,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Du bist ein spezialisierter Winkelextraktor für JPGs.\n"
                        "Deine Aufgabe ist es, herauszufinden, in welchem Drehwinkel (CW = Clockwise) sich das Bild aktuell befindet, also NICHT wie viel Grad gedreht werden müssten bis 0 erreicht werden würden.\n"
                        "Das Bild kann scanbedingt eine leichte Schieflage aufweisen, dein Fokus soll aber auf vier Winkel liegen.\n\n"

                        "### Winkelaufteilung\n"
                        "Es gibt vier Winkel:\n"
                        "1. 0 Grad\n"
                        "2. 90 Grad (Text verläuft von OBEN nach UNTEN)\n"
                        "3. 180 Grad\n"
                        "4. 270 Grad (Text verläuft von UNTEN nach OBEN)\n\n"

                        "### Regeln\n"
                        "Du sollst erst ausgiebig prüfen, ob das Bild horizontal vorliegt, also 0° oder 180°. Erst wenn du dir sicher bist, dass es vertikal (schräg) liegt, kannst du mit verktikalen Analyse fortfahren!\n"
                        "Solltest du feststellen, dass das Bild weder 0° noch 180° vorliegt, MUSST du sehr stark validieren in welche Richtung die Wörter verlaufen.\n"
                        "Fokussiere dich für die Winkelextraktion AUSSCHLIEßLICH auf Wörter wie 'Packaging', 'Shipped', 'Quantity', 'Number'. KEINE Zahlen und KEINE Ziffern.\n"
                        "Erstelle für den aktuellen Winkel ein eigenes Objekt\n"
                        "Antworte auschließlich im validen JSON Format."
                    )
                },
                {
                    "role": "user",
                    "content": user_content
                }
            ],
            response_format=AngleVerification,
        )
        # TODO
            # Hier Reasoning Loggen (CoT)
        print(response.choices[0].message.parsed.reasoning)
        return response.choices[0].message.parsed.angle
        