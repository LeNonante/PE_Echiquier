"""Joue une suite de coups sur le plateau, en arrière-plan pour ne pas bloquer le site."""

import atexit
import queue
import threading
import chess
import chess.pgn
from assets.arduino import Arduino
from assets.flux_lichess import s_abonner, se_desabonner

_arduino = None                  # connexion gardée ouverte entre deux parties
_thread = None
_stop = threading.Event()        # levé quand on demande l'arrêt
etat = {"titre": None, "en_cours": False, "erreur": None}


# ---------- D'où viennent les coups ? ----------
def coups_pgn(fichier):
    """Donne les coups d'un fichier PGN, un par un."""
    with open(fichier, encoding="utf-8") as f:
        partie = chess.pgn.read_game(f)
    for coup in partie.mainline_moves():
        yield coup


def coups_lichess(client, game_id):
    """Donne les coups d'une partie Lichess, au fur et à mesure qu'ils sont joués."""
    file = s_abonner(client, game_id)
    board = chess.Board()
    while not _stop.is_set():
        try:
            event = file.get(timeout=1)
        except queue.Empty:
            continue    # rien de nouveau : on vérifie si on doit s'arrêter, puis on réattend
        if event is None:
            break    # partie terminée
        if isinstance(event, Exception):
            raise event

        # Lichess renvoie toujours la liste complète : on ne garde que les nouveaux coups
        coups = event["moves"].split()
        if len(coups) < len(board.move_stack):
            raise RuntimeError("Un coup a été annulé sur Lichess : le plateau ne peut pas revenir en arrière")
        for uci in coups[len(board.move_stack):]:
            coup = board.parse_uci(uci)
            board.push(coup)
            yield coup
    se_desabonner(game_id, file)


# ---------- Les jouer sur le plateau ----------
def lancer(titre, coups):
    """Joue les coups en arrière-plan. Renvoie False si le plateau est déjà occupé."""
    global _thread
    if etat["en_cours"]:
        return False
    _stop.clear()
    etat.update(titre=titre, en_cours=True, erreur=None)
    _thread = threading.Thread(target=_jouer, args=(coups,), daemon=True)
    _thread.start()
    return True


def arreter():
    """Demande l'arrêt : le coup en cours se termine, puis le chariot revient au départ."""
    _stop.set()


def _jouer(coups):
    global _arduino
    try:
        if _arduino is None:
            _arduino = Arduino()
        board = chess.Board()
        for coup in coups:
            if _stop.is_set():
                break
            _arduino.jouer_coup(board, coup)
            board.push(coup)
        _arduino.retour_depart()
    except Exception as e:
        print("[lecteur]", e)
        etat["erreur"] = str(e)
        if _arduino is not None:
            _arduino.fermer()
            _arduino = None    # on se reconnectera à la prochaine partie
    finally:
        etat["en_cours"] = False


@atexit.register
def _fermeture():
    """Quand on quitte l'app : coupe l'aimant et les moteurs."""
    if _arduino is not None:
        _arduino.fermer()