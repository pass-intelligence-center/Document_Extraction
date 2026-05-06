from pydantic import BaseModel, ConfigDict, Field
from typing import Optional, List, Literal



# Wir definieren, wie die exakte Definition der Punkte aussehen muss
class DeliveryItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
   
    ItemNo: str = Field(description="Die Artikelnummer genau so, wie sie auf dem Beleg steht, sofern sie valide ist.")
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


# Fasst DeliveryItem zu einer List zusammen (Falls mehrere !UNTERSCHIEDLICHE! Items auf dem Lieferschein sind.)
class DeliveryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reasoning: str = Field(description=(
    "Schreibe hier Schritt für Schritt dein Protokoll: "
    "1. Liste alle gefundenen Nummern auf. "
    "2. Prüfe jede Nummer: Ist sie EXAKT 5-stellig (ggf. + 2-stelliger Suffix oder 'EK' als Prefix)? "
    "3. Wenn eine Nummer gekürzt werden müsste oder zu lang ist (z.B. APSK), markiere sie als 'INVALID' und schließe sie aus. "
    "4. Prüfe auf Duplikate: Wenn eine ItemNo bereits oben gelistet wurde, markiere sie als 'DUPLIKAT' und schließe sie aus. "
    "Nur Nummern, die alle Tests bestehen, dürfen in 'positions' landen."
    ))  
    positions: List[DeliveryItem]




# Ist das Schema, für das LLM bei der Angle-Bestimmung. 
class AngleVerification(BaseModel):
    reasoning: str = Field(description=(
        "Kurze Analyse: Wie liegt das Bild?\n"
        "Falls es vertikal (schräg) liegt, also NICHT 180 Grad oder 0 Grad, setze deinen GESAMTEN Fokus auf den Zeilenverlauf (von OBEN nach UNTEN oder von UNTEN nach OBEN).\n"
        "Setze deinen FOKUS AUF EINZELNE WÖRTER und überlege, ob diese von UNTEN nach OBEN oder von OBEN nach UNTEN verlaufen!"
        "Hier ist ein sauberes Identifizieren zwischen 90 Grad und 270 Grad IM Uhrzeigersinn EXTREM KRITISCH.\n"
        "     - Text von OBEN nach UNTEN = 90° CW.\n"
        "     - Text von UNTEN nach OBEN = 270° CW.\n"
    ))
    angle: Literal[0, 90, 180, 270] = Field(description="Der festgestellte Drehwinkel")