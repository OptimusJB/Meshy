# Macros
NULL = 0
CENTER = -1
RIGHT = -2
LEFT = -3
TOP = -4
BOTTOM = -5

EXPAND = -6

EPSILON = 1e-9  # constante qui permet de counter l'erreur de la virgule flottante

class Rect:
    # classe permettant de représenter une position et une taille à partir de pourcentages et de pixels (caractères)
    def __init__(self, elements=None):  # éléments de la forme de dictionnaire {"x", "y", "xp", "yp", "l", "h", "lp", "hp", "xa", "ya", "la", "ha"}
        self.crop = False
        self.pourcentage = {"x": 0.0, "y": 0.0, "largeur": 0.0, "hauteur": 0.0}
        self.pixel = {"x": 0,"y": 0, "largeur": 0, "hauteur": 0}  # offset du pourcentage (exemple 100% et pixel à -1 signifie que l'élément est à 1 caractère sur la droite)
        self.ancrage = {"x": NULL, "y": NULL, "largeur": NULL, "hauteur": NULL}
        if isinstance(elements, dict):
            CLES_POURCENTAGE = {"xp": "x", "yp": "y", "lp": "largeur", "hp": "hauteur"}
            CLES_PIXEL = {"x": "x", "y": "y", "l": "largeur", "h": "hauteur"}
            CLES_ANCRAGE = {"xa": "x", "ya": "y", "la": "largeur", "ha": "hauteur"}

            for key, value in elements.items():
                if not isinstance(value, (int, float)) or isinstance(value, bool):
                    raise ValueError("Type d'élément invalide")
                if key in CLES_POURCENTAGE:
                    self.pourcentage[CLES_POURCENTAGE[key]] = value
                elif key in CLES_PIXEL:
                    self.pixel[CLES_PIXEL[key]] = value
                elif key in CLES_ANCRAGE:
                    self.ancrage[CLES_ANCRAGE[key]] = value
                else:
                    raise ValueError(f"clé invalide : {key}")


    def was_cropped(self) -> bool:
        # renvoie True si le rect n'est pas
        return self.crop

    def calculer(self, largeur_max: int, hauteur_max: int) -> tuple[int, int, int, int]:
        # fonction qui convertit automatiquement les potentiels pourcentages en coordonnées
        # peut être utilisé dans resize_custom

        # gestion de la taille
        # on regarde si on est en expand ou pas
        pourcentage_largeur = self.pourcentage["largeur"]
        pourcentage_hauteur = self.pourcentage["hauteur"]
        pixel_largeur = self.pixel["largeur"]
        pixel_hauteur = self.pixel["hauteur"]

        if self.ancrage["largeur"] == EXPAND:
            pourcentage_largeur = 100.0
            pixel_largeur = 0
        if self.ancrage["hauteur"] == EXPAND:
            pourcentage_hauteur = 100.0
            pixel_hauteur = 0

        largeur = round(largeur_max / 100 * pourcentage_largeur)
        hauteur = round(hauteur_max / 100 * pourcentage_hauteur)
        largeur = min(largeur_max, max(1, largeur + pixel_largeur))
        hauteur = min(hauteur_max, max(1, hauteur + pixel_hauteur))


        # gestion de la position
        # on regarde si on est en ancrage ou pas
        pourcentage_x = self.pourcentage["x"]
        pourcentage_y = self.pourcentage["y"]
        pixel_x = self.pixel["x"]
        pixel_y = self.pixel["y"]

        if self.ancrage["x"] == CENTER:
            pourcentage_x = 50.0
            pixel_x = -1 * (largeur-1)//2
        elif self.ancrage["x"] == RIGHT:
            pourcentage_x = 100.0
            pixel_x = -1 * (largeur-1)
        elif self.ancrage["x"] == LEFT:
            pourcentage_x = 0.0
            pixel_x = 0

        if self.ancrage["y"] == CENTER:
            pourcentage_y = 50.0
            pixel_y = -1 * (hauteur-1) // 2
        elif self.ancrage["y"] == BOTTOM:
            pourcentage_y = 100.0
            pixel_y = -1 * (hauteur - 1)
        elif self.ancrage["y"] == TOP:
            pourcentage_y = 0.0
            pixel_y = 0


        # largeur_max et hauteur_max sont normalement des tailles, donc on soustrait par 1 pour avoir les coordonnées max
        x = int(0.5 + EPSILON + (largeur_max-1) / 100 * pourcentage_x) + pixel_x # EPSILON présent dans le cas où la virgule fait 0.4999999...
        y = int(0.5 + EPSILON + (hauteur_max-1) / 100 * pourcentage_y) + pixel_y

        # on vérifie si ça été coupé (x ou y pas dans le cadre)
        if x > largeur_max - 1 or y > hauteur_max - 1:
            self.crop = True
        else:
            self.crop = False

        x = min(largeur_max-1, max(0, x))
        y = min(hauteur_max-1, max(0, y))

        # on baisse la taille si x et y font dépasser la sous-fenêtre des dimensions imposées
        largeur = min(largeur, largeur_max - x)
        hauteur = min(hauteur, hauteur_max - y)
        return (x, y, largeur, hauteur) 