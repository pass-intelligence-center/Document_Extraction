import onnxruntime as ort
import numpy as np
from pathlib import Path
import fitz
from PIL import Image

# Konstante für den Modellpfad mit nachfolgender Prüfung
MODEL_PATH  = Path(__file__).resolve().parent.parent / "core" / "models" / "model.onnx"

if not MODEL_PATH:
    raise FileNotFoundError("Der angegebene Pfad existiert nicht, oder bereitet unbekannte schwierigkeiten:")


DOC_PATH = r"C:\Users\abaum\Desktop\Projects\Lieferscheine_auslesen\data\scans\IT_20180405_006089.pdf"

if not MODEL_PATH:
    raise FileNotFoundError("Der angegebene Pfad existiert nicht, oder bereitet unbekannte schwierigkeiten:")



class ONNXWrapper:
    def __init__(self, model_path):
        # Initialisierung der Session
        self.session = ort.InferenceSession(model_path, providers=['CPUExecutionProvider'])
        
        # Namen der Ein- und Ausgänge automatisch ziehen
        self.input_name = self.session.get_inputs()[0].name
        self.output_name = self.session.get_outputs()[0].name

    def __call__(self, x):
        """
        Ermöglicht den Aufruf: model(x)
        x muss ein NumPy-Array sein!
        """
        # Falls x noch ein PyTorch Tensor ist, konvertieren wir ihn kurz
        if hasattr(x, "detach"):
            x = x.detach().cpu().numpy()
            
        # Der eigentliche ONNX-Lauf
        # Das Dictionary verknüpft den Input-Namen mit deinen Daten
        onnx_inputs = {self.input_name: x}
        logits = self.session.run([self.output_name], onnx_inputs)
        
        # ONNX gibt immer eine Liste zurück, wir wollen nur den ersten Output
        return logits[0]


def softmax(x):
    # x.max sorgt dafür, dass die Exponenten nicht zu groß werden (Stabilität)
    e_x = np.exp(x - np.max(x, axis=-1, keepdims=True))
    return e_x / e_x.sum(axis=-1, keepdims=True)






def main():
    # --- Anwendung ---
    model = ONNXWrapper(str(MODEL_PATH))
    resize_factor = 3

    # Dummy-Bild (Batch, Channels, Height, Width)
    test_bild = np.random.randn(1, 3, 512, 512).astype(np.float32)

    doc = fitz.open(DOC_PATH)
    seite = doc[0]
    pix = seite.get_pixmap(dpi=200)
    

    img_data = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    new_size = (img_data.width // resize_factor, img_data.height // resize_factor)
    img_data = img_data.resize(new_size, Image.BILINEAR)
    
    img_data = np.array(img_data).astype(np.float32)
    img_data = img_data.transpose(2, 0, 1)
    img_data = np.expand_dims(img_data, axis=0)
    
    print(f"shape vom img: {img_data.shape}")

    # Jetzt geht dein gewünschter Syntax:
    logits = model(img_data)
    prediction = softmax(logits)

    print(f"Ergebnis-Typ: {type(prediction)}") # <class 'numpy.ndarray'>
    print(f"Shape: {prediction.shape}")
    print(f"Inhalt des Prediction: {prediction}")

    print("----------------------------------------------------------")


    # Deine aktuelle Logik mit Strings:
    folders = ["0", "90", "180", "270"]
    sorted_classes = sorted(folders, key = int)

    # Das Mapping, das dein Training generiert hat:
    class_to_idx = {cls: i for i, cls in enumerate(sorted_classes)}

    print(f"Sortierte Liste: {sorted_classes}")
    # -> ['0', '180', '270', '90']  <-- Die '1' kommt vor der '2', die vor der '9'!

    print(f"Dein Mapping:    {class_to_idx}")
    # -> {'0': 0, '180': 1, '270': 2, '90': 3}


if __name__ == "__main__":
    main()