import time
import chess
import serial
from assets.config_plateau import PORT_ARDUINO, VITESSE
from assets.mouvements import lister_deplacements, calculer_chemin


# ---------- Étape 3 : envoyer les trajets à l'Arduino ----------
class Arduino:

    def __init__(self, port=PORT_ARDUINO):
        self.serie = None
        if port is not None:
            self.serie = serial.Serial(port, 115200, timeout=60)
            time.sleep(2)                     # l'Arduino redémarre à l'ouverture du port
            self.serie.reset_input_buffer()   # on ignore le message d'accueil
        self.envoyer("G21")    # unités : mm
        self.envoyer("G90")    # positions absolues

    def envoyer(self, commande):
        """Envoie une ligne de G-code et attend la réponse "ok"."""
        print(">", commande)
        if self.serie is None:
            return
        self.serie.write((commande + "\n").encode())
        while True:
            reponse = self.serie.readline().decode(errors="ignore").strip()
            if reponse == "ok":
                return
            if reponse == "":
                raise RuntimeError("L'Arduino ne répond pas")
            if reponse.startswith(("error", "ALARM")):
                raise RuntimeError(f"GRBL refuse {commande} : {reponse}")

    def deplacer_piece(self, chemin):
        """Prend la pièce au premier point du chemin et la pose au dernier."""
        x, y = chemin[0]
        self.envoyer(f"G0 X{x} Y{y}")    # aller sous la pièce, aimant éteint
        self.envoyer("M8")               # aimant ON
        self.envoyer("G4 P0.3")          # laisser la pièce s'accrocher
        for x, y in chemin[1:]:
            self.envoyer(f"G1 X{x} Y{y} F{VITESSE}")
        self.envoyer("M9")               # aimant OFF
        self.envoyer("G4 P0.2")          # laisser la pièce se libérer

    def jouer_coup(self, board, coup):
        """Joue un coup sur le plateau. board : la position AVANT le coup."""
        for depart, arrivee, trajet in lister_deplacements(board, coup):
            self.deplacer_piece(calculer_chemin(depart, arrivee, trajet))

    def retour_depart(self):
        self.envoyer("G0 X0 Y0")
        self.envoyer("G4 P0.01")    # attend la vraie fin des mouvements

    def fermer(self):
        if self.serie is not None:
            self.serie.write(b"\x18")    # arrêt de GRBL : aimant et moteurs coupés
            self.serie.close()


if __name__ == "__main__":
    arduino = Arduino()
    try:
        board = chess.Board()
        for san in ["e4", "d5", "exd5", "Nf6"]:
            print("---", san)
            coup = board.parse_san(san)
            arduino.jouer_coup(board, coup)
            board.push(coup)
        arduino.retour_depart()
        print("Terminé")
    finally:
        arduino.fermer()