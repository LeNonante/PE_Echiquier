"""Réglages du plateau physique, à modifier ici uniquement."""

import os

TAILLE_CASE = 50    # côté d'une case, en mm
VITESSE = 3000      # vitesse avec une pièce accrochée, en mm/min

# Port de l'Arduino. None : affiche les commandes sans Arduino
if os.name == "nt":
    PORT_ARDUINO = "COM3"            # PC Windows
else:
    PORT_ARDUINO = "/dev/ttyACM0"    # Raspberry Pi
