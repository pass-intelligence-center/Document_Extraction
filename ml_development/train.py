import os
import sys
from PIL import Image
import random
import torch
import torch.nn as nn
from torch.export import Dim
from torchvision import transforms
from torch.utils.data import Dataset, DataLoader
from torch.amp import autocast, GradScaler
import onnxruntime
import numpy as np
import multiprocessing
import logging


# Den Pfad zum Root-Verzeichnis deines Projekts hinzufügen
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from shared.model_arch import MyModel

 # Logger konfigurieren
logger = logging.getLogger("TrainingLogger")
logger.setLevel(logging.INFO)
# Handler: Schreibt in die Datei 'training.log'
# Ohne zusätzliche Infos, damit deine Zeile exakt so bleibt wie dein print()
file_handler = logging.FileHandler("training.log")
file_handler.setFormatter(logging.Formatter('%(message)s'))
logger.addHandler(file_handler)



# Hierauf wird trainiert!
TRAIN_PATH = "/home/alexander/Schreibtisch/Datensätze/images_cnn/train"


# Schauen, wie es performt.
TEST_PATH = "/home/alexander/Schreibtisch/Datensätze/images_cnn/test"

# Parameter
LR = 1e-4
EPOCHS = 100
BATCH_SIZE = 64
DEVICE = 'cuda' if torch.cuda.is_available() else 'cpu'



class ImageFolderWithLabels(Dataset):
    def __init__(self, root_path, resize_factor=3):
        self.resize_factor = resize_factor
        self.to_tensor = transforms.ToTensor()
        
        # Mapping von Ordnername zu Index (z.B. {'hund': 0, 'katze': 1})
        self.classes = sorted([d for d in os.listdir(root_path) if os.path.isdir(os.path.join(root_path, d))],)

        self.class_to_idx = {cls_name: i for i, cls_name in enumerate(self.classes)}
        
        # Liste aller Bilder sammeln: (Pfad, Label_Index)
        self.samples = []
        for cls_name in self.classes:
            cls_dir = os.path.join(root_path, cls_name)
            for f in os.listdir(cls_dir):
                if f.lower().endswith(('.png', '.jpg', '.jpeg')):
                    self.samples.append((os.path.join(cls_dir, f), self.class_to_idx[cls_name]))


    def __len__(self):
        return len(self.samples)


    def __getitem__(self, idx):
        img_path, label = self.samples[idx]
        
        # Bildverarbeitung
        img = Image.open(img_path).convert('RGB')
        new_size = (img.width // self.resize_factor, img.height // self.resize_factor)
        img = img.resize(new_size, Image.BILINEAR)

        
        # Gib Bild-Tensor UND Label zurück
        return self.to_tensor(img), label





class ManageModelTraining():      
    
    
    def save_model_pth(self, epoch, model, loss):
        checkpoint = {
            "epoch": epoch,
            "model_state_dict": model.state_dict(),
            "loss": loss,
        }

        torch.save(checkpoint, f"checkpoint_epoch.pth")

        



    def load_model_pth(self, epoch, model):

        checkpoint = torch.load(f"checkpoint.pth")

        return checkpoint["epoch"], model.load_state_dict(checkpoint["model_state_dict"]), checkpoint["loss"]



    def save_model_onnx(self, model, dummy_input, filename="model.onnx"):
        model.eval()
        from torch.export import Dim
        
        # Definiere die Dimensionen
        batch_dim = Dim("batch_size", min=1, max=128)
        height_dim = Dim("height", min=128, max=4096)
        width_dim = Dim("width", min=128, max=4096)
        
        # STREICHE das Dictionary, NUTZE ein Tupel (eine Liste).
        # Damit sagst du: "Der erste Input hat diese Dimensionen". 
        # Die Namen ('input', 'x') spielen dann keine Rolle mehr!
        dynamic_shapes = (
            {0: batch_dim, 2: height_dim, 3: width_dim},
        )
        
        torch.onnx.export(
            model, 
            dummy_input, 
            filename, 
            export_params=True,
            opset_version=18, 
            input_names=['input'], 
            output_names=['output'],
            dynamic_shapes=dynamic_shapes, # <-- Hier jetzt das Tupel
            external_data=False
        )


    
    def train_model(self, object_container, params):

        # Benötigte Objekte ziehen
        model = object_container["model"]
        optimizer = object_container["optimizer"]
        criterion = object_container["criterion"]
        scaler = object_container["scaler"]


        device = params["device"]
        epochs = params["epochs"]
        current_lr = params["lr"]


        model.to(device=device)
        model.train()

        num_batches = len(object_container["dataloader_train"])
        print(f"Es liegen {num_batches} Batches im Dataloader")


        # Sentinel-Wert von float("-inf"), damit das Set befüllt ist und if val_acc < save_val_acc keine TypeError durch den Vergleich mit None schmeißt.
        save_val_acc = {float("-inf")} 
        

        save_train_loss = 0 
        save_val_loss = 0   
        patience_early_stopping = 0
        save_models = True


        # lr-Scheduler        
        best_val_loss = float('inf')
        patience_counter = 0  
        patience_scheduler = 5


        for epoch in range(epochs):

            counter = 0
            total = 0
            correct = 0
            running_loss = 0


            for batch, labels in object_container["dataloader_train"]:

                optimizer.zero_grad()

                batch = batch.to(device)
                labels = labels.to(device)
                


                # Training soll auf FP16 laufen
                with autocast(device_type=device, dtype=torch.bfloat16):

                    logits = model(batch)
                    
                    loss = criterion(logits, labels)

                
                scaler.scale(loss).backward()
                scaler.step(optimizer)
                scaler.update()


                # Accuracy Berechnung
                _, predicted = torch.max(logits.data, 1)
                total += labels.size(0)
                correct += (predicted == labels).sum().item()
                running_loss += loss.item()
            
            train_loss = running_loss / len(object_container["dataloader_train"])
            epoch_acc = 100 * correct / total

            # Hier passiert die Validierung auf dem Test-Dataset.
            val_loss, val_acc = self.evaluate_model(model=model, object_container=object_container, device=device)


            # Modell zurück auf training setzten
            model.train()


           

            # Ausgabe für train_model() und eval_model()
            logger.info(f"Epoche {epoch+1}/{epochs} | Loss - TRAIN: {train_loss:.4f} | Accuracy - TRAIN: {epoch_acc:.2f}% | Loss - EVAL {val_loss:.4f} | Accuracy - EVAL: {val_acc:.2f}")

                        

            # =========================================================================================================
            # Zustandsüberprüfungen pro Epoche
            # =========================================================================================================


            # LR-Scheduling
            if val_loss < (best_val_loss - 0.01): # Dein 1e-2 Threshold
                best_val_loss = val_loss
                patience_counter = 0
            else:
                patience_counter += 1

            if patience_counter >= patience_scheduler: 
                current_lr *= 0.5 # Manuelle LR-Senkung
                for param_group in optimizer.param_groups:
                    param_group['lr'] = current_lr
                patience_counter = 0
                print(f"LR gesenkt auf {current_lr}")




            # EARLY-STOPPING, falls kritische Bedingung eintritt:
            if save_train_loss > train_loss and save_val_loss < val_loss:
                
                patience_early_stopping += 1
                save_models = False

            else:
                patience_early_stopping = 0
                # Wichtig: Hier wird die Speichermöglichkeit wieder ermöglicht. 
                save_models = True
                
            if patience_early_stopping == 3:
                logger.info(f"Training wurde aufgrund von EARLY STOPPIN angehalten: Train Loss zuvor: {save_train_loss} | Train Loss: {train_loss} | Val Loss vorher: {save_val_loss} | Val Loss: {val_loss}")
                break

            save_train_loss = train_loss
            save_val_loss = val_loss



            # Abfrage, ob gespeichert werden kann
            if val_acc > max(save_val_acc) and save_models:
                
                # speichern in .pth
                self.save_model_pth(model=model, epoch=epoch, loss=loss)

                # speichern in .onnx
                self.save_model_onnx(model=model, dummy_input=batch)
                model.train() # Muss wieder auf train gesetzt werden, da es durch onnx auf .eval() gesetzt wurde.

            # hier wird val_acc nicht mehr gecheckt.
            save_val_acc.add(val_acc)


            if epoch+1 == epochs and save_models:

                # speichern in .pth
                self.save_model_pth(model=model, epoch=epoch, loss=loss)

                # speichern in .onnx
                self.save_model_onnx(model=model, dummy_input=batch)


    
    def evaluate_model(self, model, object_container, device):

        # Container auspacken.
        criterion = object_container["criterion"]
        scaler = object_container["scaler"]
        dataloader_test = object_container["dataloader_test"]


        model.eval()
        model.to(device=device)

        

        total = 0
        correct = 0
        running_loss = 0


        for batch, labels in dataloader_test:           

            batch = batch.to(device)
            labels = labels.to(device)

            with torch.no_grad():

                with torch.autocast(device_type=device, dtype=torch.bfloat16):
                    logits = model(batch)

                    loss = criterion(logits, labels)
                
                
                # Accuracy Berechnung
                _, predicted = torch.max(logits.data, 1)
                total += labels.size(0)
                correct += (predicted == labels).sum().item()
                running_loss += loss.item()


        epoch_acc = 100 * correct / total
        average_epoch_loss = running_loss / len(dataloader_test)
        

               
        return average_epoch_loss, epoch_acc

   


def random_padding_collate_fn(batch):
    # 'batch' ist jetzt eine Liste von (image_tensor, label) Tupeln.
    # Wir entpacken das:
    images = [item[0] for item in batch]
    labels = torch.tensor([item[1] for item in batch])
    
    # Jetzt arbeiten wir nur noch mit den Bildern (die Tensoren sind)
    max_h = max([img.shape[1] for img in images])
    max_w = max([img.shape[2] for img in images])
    
    target_h = int(max_h * 1.1)
    target_w = int(max_w * 1.1)
    
    padded_batch = []
    for img in images:
        diff_h = target_h - img.shape[1]
        diff_w = target_w - img.shape[2]
        
        pad_left = random.randint(0, diff_w)
        pad_right = diff_w - pad_left
        pad_top = random.randint(0, diff_h)
        pad_bottom = diff_h - pad_top
        
        padded_img = transforms.functional.pad(
            img, 
            (pad_left, pad_top, pad_right, pad_bottom), 
            fill=0.9, 
            padding_mode='constant'
        )
        padded_batch.append(padded_img)
    
    # Wir geben die gestackten Bilder UND die Labels zurück!
    return torch.stack(padded_batch), labels





def main():

    cnn_model = MyModel(in_channels=3, out_features=4)

    dataset_train = ImageFolderWithLabels(root_path=TRAIN_PATH)
    dataset_test = ImageFolderWithLabels(root_path=TEST_PATH)

    dataloader_train = DataLoader(dataset=dataset_train, batch_size=BATCH_SIZE, shuffle=True, num_workers=5, collate_fn=random_padding_collate_fn, prefetch_factor=50)
    dataloader_test = DataLoader(dataset=dataset_test, batch_size=BATCH_SIZE, shuffle=True, num_workers=5, collate_fn=random_padding_collate_fn, prefetch_factor=50)

    optimizer = torch.optim.Adam(cnn_model.parameters(), lr=LR)
    criterion = nn.CrossEntropyLoss()

    scaler = GradScaler(device=DEVICE)

    object_container = {
        "model": cnn_model,
        "dataloader_train": dataloader_train,
        "dataloader_test": dataloader_test,
        "optimizer": optimizer,
        "criterion": criterion,
        "scaler": scaler,
    }

    params = {
        "lr": LR,
        "epochs": EPOCHS,
        "device": DEVICE,
    }


    manager = ManageModelTraining()
    manager.train_model(object_container=object_container, params=params)

    


if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()




None