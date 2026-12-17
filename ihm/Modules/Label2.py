import curses
from Modules import Widget
from Modules.Log import log

class Label(Widget.Widget):
    def __init__(self, texte=""):
        super().__init__()
        self._texte = ""
        self.set_texte(texte, True)
        self.style = curses.A_NORMAL
        self.modifier_rect({}, {}, {"largeur":self.rect.EXPAND, "hauteur":self.rect.EXPAND})

    def get_texte(self):
        return self._texte

    def set_texte(self, texte:str, retour_ligne=True):

        # TODO peut-être mettre une vérification de texte identique au précédent pour éviter de tout refaire
        self._texte = texte
        self.retour_ligne = retour_ligne


    def draw_custom(self):
        # on met un try au cas où la fenêtre est trop petite
        if not self.do_draw:
            return

        # on détermine le style
        if self._selected:
            self.style = curses.A_REVERSE
        else:
            self.style = curses.A_NORMAL
        try:
            x = 0
            y = 0
            compteur = 0
            while (compteur < len(self._texte)):    # on écrit lettre par lettre et on passe à la ligne suivante si on arrive à la fin
                try:
                    self.ecran.addstr(y, x, self._texte[compteur], self.style)
                    x += 1
                except curses.error:
                    y += 1
                    x = 0

        except curses.error:
            pass