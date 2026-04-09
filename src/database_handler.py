from pathlib import Path
import sqlite3
import logging



# TODO Hier soll ein Logging stattfinden in ein projektweites Logging-File


class DataBaseHandler():
    def __init__(self):

        # __file__ = aktuelles Root-Verzeichnis, .resolve() = absoluter Pfad, .parent = eine Pfadebene nach oben. 
        self.BASE_DIR = Path(__file__).resolve().parent.parent
        
        # Aus dem Rootverzeichnis (Projektverzeichnis) in das Unterverzeichnis mit dem DB (.sqlite)-File wechseln
        self.db_path = self.BASE_DIR / "data" / "database.sqlite"


        self.db_path.parent.mkdir(parents = True, exist_ok = True)  # Falls schon da: mit exist_ok = True läuft der Code einfach weiter!
        self.__create_table()



    # Verbindung zur DB aufbauen (.connect())
    def _get_connection(self):
        return sqlite3.connect(self.db_path)
    
    
    # Erstellen der Tabelle
    def __create_table(self):
        query = """
        CREATE TABLE IF NOT EXISTS Tabelle(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    filename TEXT NOT NULL,
                    zeitpunkt DATETIME DEFAULT CURRENT_TIMESTAMP
                    )    
        """

        # Hier wird der Rückgabewert der _get_connection (.connect) genommen und direkt executed. ! Aber ohne Cursor, der wird intern bei conn.execute() erstellt!
        with self._get_connection() as conn:
            conn.execute(query)



    # Neuen DB-Eintrag in die DB einpflegen
    def _insert_file(self, filename_of_handled_file : str):
        
        if not isinstance(filename_of_handled_file, str):
            raise TypeError(f"Ungültiger Variablen-Typ bei: {type(filename_of_handled_file)}. Es muss ein String sein.")
        
        # überprüfen, ob es einen Fehler mit der übergebenen Datei gibt:
        if not filename_of_handled_file or len(filename_of_handled_file) < 3:
            raise ValueError(f"Ungültiger Dateiname: {filename_of_handled_file}. Er ist zu kurz oder leer.")
        
        # SQL-Befehl
        query = "INSERT INTO Tabelle (filename) VALUES (?)"
        
        # ausführen mit .conn()
        with self._get_connection() as conn:
            conn.execute(query, (filename_of_handled_file,))
            conn.commit()



    
    def _get_all_filenames(self):
        
        
        query = "SELECT filename FROM Tabelle"

        with self._get_connection() as conn:
            # Cursor erstellen
            cursor = conn.cursor()
            # cursor query ausführen lassen
            cursor.execute(query)
            
            # setcomprehension wird durchgeführt, und eine set zurückgegeben 
            return {row[0] for row in cursor}