"""Premier test Python -> Arduino (GRBL) : joue un coup avec les moteurs et l'aimant.

Installation : pip install pyserial
Lancement    : python test_grbl.py
Fermer le moniteur série de l'IDE Arduino avant (un seul programme à la fois sur le port).
"""

import time
import serial

PORT = "COM3"           # à adapter ; sur le Raspberry Pi : "/dev/ttyACM0"
TAILLE_CASE = 50        # mm, à confirmer avec la mécanique
COUP = "e2e4"


def envoyer(arduino, commande):
    """Envoie une ligne de G-code et attend la réponse "ok"."""
    print(">", commande)
    arduino.write((commande + "\n").encode())
    while True:
        reponse = arduino.readline().decode(errors="ignore").strip()
        if reponse == "ok":
            return
        if reponse == "":
            raise RuntimeError("L'Arduino ne répond pas")
        if reponse.startswith(("error", "ALARM")):
            raise RuntimeError(f"GRBL refuse {commande} : {reponse}")


def position(case):
    """Centre d'une case en mm. Exemple : "e2" -> (225, 75)."""
    colonne = "abcdefgh".index(case[0])
    ligne = int(case[1]) - 1
    return (colonne + 0.5) * TAILLE_CASE, (ligne + 0.5) * TAILLE_CASE


def jouer(arduino, coup):
    x1, y1 = position(coup[:2])
    x2, y2 = position(coup[2:4])
    envoyer(arduino, f"G0 X{x1} Y{y1}")          # aller sous la pièce, aimant éteint
    envoyer(arduino, "M8")                       # aimant ON
    envoyer(arduino, "G4 P0.3")                  # laisser la pièce s'accrocher
    envoyer(arduino, f"G1 X{x2} Y{y2} F1500")    # glisser jusqu'à l'arrivée
    envoyer(arduino, "M9")                       # aimant OFF


if __name__ == "__main__":
    with serial.Serial(PORT, 115200, timeout=60) as arduino:
        time.sleep(2)                  # l'Arduino redémarre à l'ouverture du port
        arduino.reset_input_buffer()   # on ignore le message d'accueil
        try:
            envoyer(arduino, "G21")    # unités : mm
            envoyer(arduino, "G90")    # positions absolues
            jouer(arduino, COUP)
            envoyer(arduino, "G0 X0 Y0")    # retour au point de départ
            envoyer(arduino, "G4 P0.01")    # attend la vraie fin des mouvements
            print("Coup terminé")
        finally:
            arduino.write(b"\x18")     # arrêt de GRBL : aimant et moteurs coupés, même en cas d'erreur
