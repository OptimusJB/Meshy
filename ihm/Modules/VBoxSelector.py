import curses
from pickle import FALSE

from Modules import Widget
from Modules.Label import Label
from Modules.Log import log


class VBoxSelector(Widget.Widget):
    # il s'agit d'un module prenant une liste de labels, et permettant de choisir entre tous
    def __init__(self):
        super().__init__()
        self.selected = 0
        self.y_offset = 0

    def draw_custom(self):
        hauteur = self.get_dimensions()[1]
        hauteurs = [label.size[1] for label in self.fils]  # une seule fois

        if 0 <= self.selected < len(self.fils):
            debut = sum(hauteurs[:self.selected])
            fin = debut + hauteurs[self.selected]
            if debut < self.y_offset:  # sélection au-dessus de la fenêtre
                self.y_offset = debut
            elif fin > self.y_offset + hauteur:  # sélection sous la fenêtre
                self.y_offset = fin - hauteur

        # bornes : pas d'offset négatif, pas de vide en bas
        self.y_offset = max(0, min(self.y_offset, sum(hauteurs) - hauteur))

        y = -self.y_offset
        for i, (label, nb_lignes) in enumerate(zip(self.fils, hauteurs)):
            label.y = y
            y += nb_lignes

            label.do_draw = 0 <= label.y < hauteur
            if not label.do_draw:
                continue

            label.style = curses.A_REVERSE if i == self.selected else curses.A_NORMAL

            # mise à jour de la position
            label.resize(self.ecran)

    def clear(self):
        for fils in list(self.fils):
            self.remove_child(fils)

    def selection(self, label_select):
        pass    # à réécrire dans les classes filles, pour faire quelque chose quand on sélectionne un label

    def input_custom(self, touche: int) -> bool:
        if len(self.fils) > 0:
            if touche == curses.KEY_UP:
                self.selected = (self.selected - 1) % len(self.fils)
                self.fils[self.selected].ask_focus()
                return True
            elif touche == curses.KEY_DOWN:
                self.selected = (self.selected + 1) % len(self.fils)
                self.fils[self.selected].ask_focus()
                return True
        return False