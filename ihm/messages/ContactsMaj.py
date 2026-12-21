from textual.message import Message

class ContactsMaj(Message):
    def __init__(self, contacts:list):
        super().__init__()
        self.contacts = contacts    # contient tous les nouveaux Contacts