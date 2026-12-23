import sqlite3
from Log import log

DB_PATH = "data.db"

class DataBase:
    def __init__(self):
        self.db = None
        self.db_opened = False

    def try_open_db(self, path) -> bool:
        try:
            self.db = sqlite3.connect(path)
        except (sqlite3.OperationalError, sqlite3.DatabaseError) as error:
            log.log(f"impossible d'ouvrir la base de données : {error}")
            self.db_opened = False
            return False

        # on regarde si la base est vide ou pas
        cursor = self.db.cursor()
        cursor.execute(
            "SELECT name FROM sqlite_schema WHERE type='table' AND name='Contacts';"
        )
        if not cursor.fetchone():
            # la table Contacts n'existe pas, donc on suppose que la bdd est vide
            # on crée les différentes tables
            cursor.execute("CREATE TABLE Compagnons(id INTEGER, public_key TEXT, PRIMARY KEY(id AUTOINCREMENT))")
            cursor.execute("CREATE TABLE Contacts(id INTEGER, public_key TEXT, id_compagnon INTEGER, PRIMARY KEY(id AUTOINCREMENT), FOREIGN KEY(id_compagnon) REFERENCES Compagnons(id))")
            cursor.execute("CREATE TABLE Messages(id INTEGER, id_envoyeur INTEGER, id_receveur INTEGER, message TEXT, PRIMARY KEY (id AUTOINCREMENT), FOREIGN KEY (id_envoyeur) REFERENCES Contacts(id), FOREIGN KEY (id_receveur) REFERENCES Contacts(id))")
            cursor.execute("CREATE TABLE Canaux(id INTEGER, secret TEXT, id_compagnon INTEGER, PRIMARY KEY(id AUTOINCREMENT), FOREIGN KEY(id_compagnon) REFERENCES Compagnons(id))")
            cursor.execute("CREATE TABLE MessagesCanaux(id INTEGER, is_self INTEGER, id_canal INTEGER, message TEXT, PRIMARY KEY(id AUTOINCREMENT), FOREIGN KEY (id_canal) REFERENCES Canaux(id))")
            self.db.commit()
        self.db_opened = True
        return True

    def close_db(self) -> None:
        if self.db_opened:
            self.db.close()
            self.db = None
            self.db_opened = False
            log.log("database fermée")
            return

    def get_compagnon_id(self, compagnon_key:str) -> int | None:
        cursor = self.db.cursor()
        cursor.execute("SELECT id from Compagnons WHERE public_key = ?", (compagnon_key,))
        resultat = cursor.fetchall()
        if len(resultat) != 1:
            return None
        return resultat[0][0]

    def auto_create_compagnon(self, compagnon_key:str):
        # crée le compagnon dans la bdd si celui-ci n'existe pas
        cursor = self.db.cursor()
        cursor.execute("SELECT * FROM Compagnons WHERE public_key = ?", (compagnon_key,))
        if not cursor.fetchall():
            # on crée l'utilisateur
            cursor.execute("INSERT INTO Compagnons(public_key) VALUES (?)", (compagnon_key,))
            last_id = cursor.lastrowid

            # l'utilisateur doit aussi être présent dans ses contacts
            cursor.execute("INSERT INTO Contacts(public_key, id_compagnon) VALUES (?, ?)", (compagnon_key, last_id,))
            self.db.commit()

    def auto_create_contact(self, compagnon_key:str, contact_key:str):
        if self.get_contact_id(compagnon_key, contact_key) is None:
            cursor = self.db.cursor()
            self.auto_create_compagnon(compagnon_key)
            compagnon_id = self.get_compagnon_id(compagnon_key)
            cursor.execute("INSERT INTO Contacts(public_key, id_compagnon) VALUES (?, ?)", (contact_key, compagnon_id,))
            self.db.commit()

    def get_messages(self, compagnon_key : str, contact_key:str) -> list:
        # renvoie la liste de tous les messages échangés entre les deux compagnons
        cursor = self.db.cursor()
        cursor.execute("""SELECT Envoyeurs.public_key, Receveurs.public_key, Messages.message
        FROM Messages
        JOIN Contacts AS Envoyeurs ON Messages.id_envoyeur = Envoyeurs.id
        JOIN Contacts AS Receveurs ON Messages.id_receveur = Receveurs.id
        JOIN Compagnons ON Envoyeurs.id_compagnon = Compagnons.id
                       AND Receveurs.id_compagnon = Compagnons.id
        WHERE Compagnons.public_key = ?
          AND ((Envoyeurs.public_key = ? AND Receveurs.public_key = ?)
            OR (Envoyeurs.public_key = ? AND Receveurs.public_key = ?))
        ORDER BY Messages.id ASC""", (compagnon_key, compagnon_key, contact_key, contact_key, compagnon_key))
        return cursor.fetchall()

    def get_contact_id(self, compagnon_key : str, contact_key: str) -> int | None:
        cursor = self.db.cursor()
        cursor.execute("SELECT Contacts.id FROM Contacts JOIN Compagnons ON Compagnons.id = Contacts.id_compagnon WHERE Compagnons.public_key = ? AND Contacts.public_key = ?", (compagnon_key, contact_key,))
        resultat = cursor.fetchall()
        if len(resultat) != 1:
            return None
        return resultat[0][0]

    def add_contact_receive_message(self, compagnon_key:str, contact_key:str, message:str):
        self.auto_create_contact(compagnon_key, contact_key)
        cursor = self.db.cursor()
        id_contact = self.get_contact_id(compagnon_key, contact_key)
        id_self = self.get_contact_id(compagnon_key, compagnon_key)
        cursor.execute("INSERT INTO Messages(id_envoyeur, id_receveur, message) VALUES (?, ?, ?)", (id_contact, id_self, message,))
        self.db.commit()

    def add_contact_send_message(self, compagnon_key: str, contact_key: str, message: str):
        self.auto_create_contact(compagnon_key, contact_key)
        cursor = self.db.cursor()
        id_contact = self.get_contact_id(compagnon_key, contact_key)
        id_self = self.get_contact_id(compagnon_key, compagnon_key)
        cursor.execute("INSERT INTO Messages(id_envoyeur, id_receveur, message) VALUES (?, ?, ?)", (id_self, id_contact, message,))
        self.db.commit()

    def auto_create_canal(self, compagnon_key:str, canal_secret:str):
        if self.get_canal_id(compagnon_key, canal_secret) is None:
            cursor = self.db.cursor()
            self.auto_create_compagnon(compagnon_key)
            compagnon_id = self.get_compagnon_id(compagnon_key)
            cursor.execute("INSERT INTO Canaux(secret, id_compagnon) VALUES (?, ?)", (canal_secret, compagnon_id,))
            self.db.commit()

    def get_canal_id(self, compagnon_key:str, canal_secret:str):
        cursor = self.db.cursor()
        cursor.execute("SELECT Canaux.id FROM Canaux JOIN Compagnons ON Compagnons.id = Canaux.id_compagnon WHERE Compagnons.public_key = ? and Canaux.secret = ?", (compagnon_key, canal_secret))
        resultat = cursor.fetchall()
        if len(resultat) != 1:
            return None
        return resultat[0][0]

    def add_canal_message(self, compagnon_key: str, canal_secret: str, message: str, is_self: bool):
        self.auto_create_canal(compagnon_key, canal_secret)
        id_canal = self.get_canal_id(compagnon_key, canal_secret)
        cursor = self.db.cursor()
        cursor.execute("INSERT INTO MessagesCanaux(id_canal, message, is_self) VALUES (?, ?, ?)", (id_canal, message, is_self,))
        self.db.commit()

    def get_messages_canaux(self, compagnon_key: str, canal_key:str) -> list:
        # renvoie la liste de tous les messages échangés dans le canal
        cursor = self.db.cursor()
        cursor.execute("""SELECT message, is_self FROM MessagesCanaux JOIN Canaux ON Canaux.id = MessagesCanaux.id_canal JOIN Compagnons ON Compagnons.id = Canaux.id_compagnon WHERE Compagnons.public_key = ? AND Canaux.secret = ? ORDER BY MessagesCanaux.id ASC""", (compagnon_key, canal_key))
        return cursor.fetchall()

database = DataBase()
database.try_open_db(DB_PATH)