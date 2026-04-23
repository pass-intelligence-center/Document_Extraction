import onnxruntime as ort
import numpy as np
import fitz
from PIL import Image




DOC_PATH = r"C:\Users\abaum\Desktop\Projects\Lieferscheine_auslesen\data\scans\IT_20180405_006089.pdf"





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
        # Das Dictionary verknüpft den Input-Namen mit den Daten
        onnx_inputs = {self.input_name: x}
        logits = self.session.run([self.output_name], onnx_inputs)
        
        # ONNX gibt immer eine Liste zurück, wir wollen nur den ersten Output
        logits = logits[0]
        prediction = self._softmax(logits)                  # Es wird direkt eine Softmax auf die Predictions angewandt
        
        return prediction

    # statische Funktion, da hier keine Abhängigkeit besteht zum Klassenzustand. 
    @staticmethod
    def _softmax(x):
        # x.max sorgt dafür, dass die Exponenten nicht zu groß werden (Stabilität)
        e_x = np.exp(x - np.max(x, axis=-1, keepdims=True))

        return e_x / e_x.sum(axis=-1, keepdims=True)
    




class InterpretPrediction():

    @staticmethod
    def process_prediction(probs):

        # WICHTIG: Das hier erwartete Array ist um seine Batchdim erleichtert worden (prediction = prediction[0])
        predicted_box = np.argmax(probs)
        

        prediction_mapping = {
            0: 0, 
            1: 90,
            2: 180,
            3: 270,   
        }

        predicted_angle = prediction_mapping[predicted_box]

        confidence_model = probs[predicted_box]

        return predicted_angle, confidence_model



        



        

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


if __name__ == "__main__":
    main()