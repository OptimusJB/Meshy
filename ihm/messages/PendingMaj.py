from textual.message import Message

class PendingMaj(Message):
    def __init__(self, pending:list):
        super().__init__()
        self.pending = pending    # contient tous les nouveaux Contacts