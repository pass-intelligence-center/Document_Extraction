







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