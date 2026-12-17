from Modules.Widget import Widget

# Container qui englobe ses fils
class Container(Widget):
    def __init__(self):
        super().__init__()

    def get_children_biggest_dimensions(self):

    def child_rect_changed(self):
        # on check la taille de tous les fils, et on prend la taille du plus grand