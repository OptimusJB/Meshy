from textual.message import Message

class ContactMessage(Message):
    def __init__(self, infos_message:dict, contact:list):
        super().__init__()
        self.infos = infos_message    # contient les infos du message
        self.contact = contact # contient les infos du/des contacts