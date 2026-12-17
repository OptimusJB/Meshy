import curses
from Modules import Widget
from Modules.Log import log

CENTER = -1

class Label(Widget.Widget):
    def __init__(self, texte=""):
        super().__init__()
        self._texte = ""
        self.set_texte(texte, True)
        self.style = curses.A_NORMAL

    def get_texte(self):
        return self._texte

    def set_texte(self, texte:str, retour_ligne=True, largeur_max = None):
        # si largeur_max est défini, on coupe le __texte pour qu'il ne dépasse pas cette largeur, en supposant que le retour à la ligne est activé
        # largeur_max peut être un float ou un int (pourcentage ou nombre de colonnes)
        # Note : le retour à la ligne n'est pas automatique dans le cas où largeur_max n'est pas atteint (quand pas assez de place)

        # TODO peut-être mettre une vérification de texte identique au précédent pour éviter de tout refaire
        self._texte = texte
        self.retour_ligne = retour_ligne

        if largeur_max is None:
            self.rect.pixel["largeur"] = max(len(texte), 1) + 1
        else:
            self.rect.pixel["largeur"] = max(largeur_max, 1) + 1

        if self.retour_ligne:
            self.rect.pixel["hauteur"] = len(self.get_lignes())

        # on appelle resize pour que le label soit redessiné avec la nouvelle taille
        if self.ecran is not None and self.parent is not None:
            self.resize(self.parent.ecran)

    def get_lignes(self):
        if not self.retour_ligne or not self._texte:
            return [str(self._texte)]
        liste = []
        texte_split = self._texte.split(" ")
        ligne_actuelle = ""
        avancement = 0

        while avancement < len(texte_split):
            premier_mot = True
            while len(ligne_actuelle + texte_split[avancement]) < self.rect.pixel["largeur"] - self.rect.pixel["x"] or premier_mot:
                premier_mot = False
                ligne_actuelle = ligne_actuelle + texte_split[avancement] + " "
                avancement += 1
                if avancement == len(texte_split):
                    break
            if ligne_actuelle[-1] == " ":
                ligne_actuelle = ligne_actuelle[:-1]
            liste.append(ligne_actuelle)
            ligne_actuelle = ""
        return liste

    def draw_custom(self):
        # on met un try au cas où la fenêtre est trop petite
        if not self.do_draw:
            return
        try:
            lignes = self.get_lignes()
            x = 0#self.x
            if x == CENTER:
                x = round(self.pourcentage_vers_coordonnes(50)[0] - len(self._texte) / 2)
            y = 0#self.y
            if y == CENTER:
                y = round(self.pourcentage_vers_coordonnes(50)[1] - len(lignes) / 2)

            for ligne_actuelle in lignes:
                #log.log(ligne_actuelle)
                self.ecran.addstr(y, x, ligne_actuelle, self.style)
                y += 1

        except curses.error:
            pass