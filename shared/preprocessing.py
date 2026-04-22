from PIL import Image
import random
import fitz
import numpy as np



class ImagePreprocessor():
    def __init__(self, resize_factor, padding_color):
        self.resize_factor = resize_factor
        self.padding_color = padding_color
        
    
    # Hier wird das Img preprocessed.   !!Wichtig!! -> Es muss als img (Image-Objekt) übergeben werden
    def preprocess(self, img):
        
        # Bild auf im Training erfolgte größe skalieren lassen
        img = self._resize_img(img)

        # Zielwerte NACH Padding bestimmen
        target_width = int(img.width * 1.1)
        target_height = int(img.height * 1.1)

        dif_width = target_width - img.width
        dif_height = target_height - img.height
        
        # Padding bestimmen
        padding_left = random.randint(0,dif_width)
        padding_right = dif_width - padding_left
        padding_top = random.randint(0, dif_height)
        padding_bottom = dif_height - padding_top


        # Bild in ein Numpy-Array umwandeln und normalisieren.
        img_array = (np.array(img) / 255.0).astype(np.float32)


        # Padding mit np.pad anwenden.
        padded_img = np.pad(
            array=img_array,
            pad_width= (
                (padding_top, padding_bottom),
                (padding_left, padding_right),
                (0, 0)
            ),
            constant_values=self.padding_color,
            mode='constant'
        )

       

        # Dimensionssteuerungj (Kanäle nach vorne, Batchdimension hinzufügen.)
        padded_img = padded_img.transpose(2, 0, 1)
        padded_img = np.expand_dims(padded_img.astype(np.float16), axis = 0)                       # Zusätzlich noch auf FP16 casten



        preprocessed_img = padded_img


        return preprocessed_img
        


    def _resize_img(self, img):

        new_size = (img.width // self.resize_factor, img.height // self.resize_factor)

        resized_img = img.resize(new_size, Image.BILINEAR  )


        return resized_img



