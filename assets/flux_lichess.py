"""Lichess n'accepte qu'un seul flux par partie : on en ouvre un, partagé entre la page web et le plateau."""

import queue
import threading
import time
from assets.lichess_api_functions import stream_partie_events

EN_COURS = ("created", "started")

_abonnes = {}     # game_id -> files d'attente de ceux qui suivent la partie
_derniers = {}    # game_id -> (heure de réception, état complet de la partie)
_verrou = threading.Lock()


def s_abonner(client, game_id):
    """Renvoie une file qui reçoit l'état actuel de la partie, puis chaque nouvel évènement.
    Elle reçoit None quand la partie est finie, ou une exception si la connexion est perdue."""
    file = queue.Queue()
    with _verrou:
        if game_id not in _abonnes:
            _abonnes[game_id] = []
            threading.Thread(target=_ecouter, args=(client, game_id), daemon=True).start()
        elif game_id in _derniers:
            file.put(_etat_actuel(game_id))
        _abonnes[game_id].append(file)
    return file


def se_desabonner(game_id, file):
    with _verrou:
        if file in _abonnes.get(game_id, []):
            _abonnes[game_id].remove(file)


def _etat_actuel(game_id):
    """Dernier état connu, en retirant à la pendule le temps écoulé depuis."""
    recu, etat = _derniers[game_id]
    etat = dict(etat)
    nb_coups = len(etat["moves"].split())
    pendule = "wtime_ms" if nb_coups % 2 == 0 else "btime_ms"
    if nb_coups >= 2 and etat["clock_initial_ms"] is not None and etat[pendule] is not None:
        etat[pendule] = max(0, etat[pendule] - int((time.time() - recu) * 1000))
    return etat


def _ecouter(client, game_id):
    """Reçoit les évènements de Lichess et les distribue à tous les abonnés."""
    fin = None
    echecs = 0
    while True:
        try:
            for event in stream_partie_events(client, game_id):
                echecs = 0
                with _verrou:
                    ancien = _derniers.get(game_id, (0, {}))[1]
                    _derniers[game_id] = (time.time(), {**ancien, **event, "type": "full"})
                    for file in _abonnes[game_id]:
                        file.put(event)
                if event["status"] not in EN_COURS:
                    break
            if game_id in _derniers and _derniers[game_id][1]["status"] not in EN_COURS:
                break    # partie terminée
        except Exception as e:
            fin = e
        echecs += 1
        if echecs >= 5:
            fin = fin or RuntimeError("Lichess ferme la connexion")
            break
        time.sleep(2)    # connexion coupée : on réessaie
        fin = None
    with _verrou:
        for file in _abonnes.pop(game_id):
            file.put(fin)
        _derniers.pop(game_id, None)