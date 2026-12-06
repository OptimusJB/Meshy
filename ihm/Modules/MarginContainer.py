import curses

from Modules import Widget
from Modules.Log import log
from Modules.Signals import signals
import time

class MarginContainer(Widget.Widget):
    # container une marge autour de son fils (qui possède un x, y et size)
    # utile quand association avec BoxContainer (exemple : BoxContainer --> MarginContainer --> Label)
    def __init__(self):
        super().__init__()
        self.marges = [0, 0, 0, 0] # haut, gauche, bas, droite
        self.x = 0
        self.y = 0
        self.size = [0, 0]  # largeur, hauteur

    def resize_custom(self, largeur_max, hauteur_max) -> tuple[int, int, int, int]:
        haut, gauche, bas, droite = self.marges
        x = min(gauche, largeur_max - 1)
        y = min(haut, hauteur_max - 1)

        # size = taille extérieure (marges comprises), pourcentages calculés sur le parent
        largeur, hauteur = self.auto_convert(self.size[0], self.size[1], largeur_max, hauteur_max)

        # contenu = taille extérieure moins les deux marges
        largeur = max(min(largeur, largeur_max) - gauche - droite, 1)
        hauteur = max(min(hauteur, hauteur_max) - haut - bas, 1)

        # on s'assure de ne pas dépasser de la fenêtre
        largeur = min(largeur, largeur_max - x)
        hauteur = min(hauteur, hauteur_max - y)
        return (x, y, largeur, hauteur)