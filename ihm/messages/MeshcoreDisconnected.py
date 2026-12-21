from textual.message import Message

class MeshcoreDisconnected(Message):
    def __init__(self):
        super().__init__()