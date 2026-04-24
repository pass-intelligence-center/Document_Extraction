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
        
        # Hier wird die Batchdim weggecastet.
        probs = np.squeeze(probs)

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
        
        return predicted_angle, confidence_model * 100      #Hochskalieren auf Prozentzahl.


    @staticmethod
    def check_confidence(confidence_cnn, ALLOWED_CONFIDENCE):

        # Flag, um im ProcessAll zu checken, was zu tun ist. 
        confidence_ok = False
        if confidence_cnn > ALLOWED_CONFIDENCE:
            confidence_ok = True
            
            
            return confidence_ok
        
        
        return confidence_ok


    @staticmethod
    def evaluate_stategy(predicted_angle_list, loop_counter, confidence_ok_list):

        loop_counter += 1
        
        # Sobald die While-Schleife 5 mal gelaufen ist und wir 5 Predictions haben wird die Confidence auf mind. 4 erwartet. 
        if loop_counter == 5:
            confidence_ok_list = [confidence_ok for confidence_ok in confidence_ok_list if confidence_ok == True]
            
            # Umwandlung der Liste in ein Set und doppelte Elemente Fangen.
            all_angles_same = len(set(predicted_angle_list)) == 1
            

            # Wenn Qualitätssicherung erfüllt, wird ein False (is_in_evaluation) und die Anzahl der Loops zurückgegeben.
            if len(confidence_ok_list) >= 4 and all_angles_same:
                return "SUCCESS", loop_counter
            

            # Wenn nicht alle Winkel gleich vorhergesagt wurden ein Reject-statement
            if not all_angles_same:
                return "REJECT_UNSTABLE_ANGLEDETECTION", loop_counter
            

            # Wenn die confidence nicht hoch genug ist:
            return "REJECT_LOW_CONFIDENCE", loop_counter    

        
        # Status-Statement wird gesetzt, dass das Dokument um 90° CW gedreht werden muss. Dann beginnt die Schleife von vorne. 
        if predicted_angle_list[0] in [90, 270]:
            return "ROTATE_DOC_90_DEGREES", loop_counter
        


        return "CONTINUE", loop_counter


       

        
