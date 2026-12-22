from textual.message import Message

class Ack(Message):
    def __init__(self, code):
        super().__init__()
        self.code = code