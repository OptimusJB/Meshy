from textual.message import Message

class CanalMessage(Message):
    def __init__(self, infos_message:dict):
        super().__init__()
        self.infos = infos_message    # contient les infos du message