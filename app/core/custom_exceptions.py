from typing import List







# Fehlerklasse für PDF-Handling
class PDFProcessingError(Exception):
    def __init__(self, message, file_name):
        super().__init__(message)
        self.file_name = file_name



# Fehlerklasse für das B64-Kodieren
class ImageEncodingB64Error(Exception):
    def __init__(self, message, file_name):
        super().__init__(message)
        self.file_name = file_name



class EnvConstDoesNotExistError(Exception):
    def __init__(self, message, missing_const: list):
        super().__init__(message)
        self.missing_const = missing_const