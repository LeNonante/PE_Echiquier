import chess
from assets.config_plateau import TAILLE_CASE

COLONNES = "abcdefghijkl"    # a à h : le plateau ; i à l : le cimetière, à droite


# ---------- Étape 1 : quelles pièces bougent ? ----------
def lister_deplacements(board, coup):
    """Liste les pièces à bouger, dans l'ordre : [(départ, arrivée, trajet), ...]"""
    depart = chess.square_name(coup.from_square)
    arrivee = chess.square_name(coup.to_square)

    if board.is_castling(coup):
        ligne = depart[1]
        if board.is_kingside_castling(coup):
            tour = ("h" + ligne, "f" + ligne, "lignes")
        else:
            tour = ("a" + ligne, "d" + ligne, "lignes")
        return [(depart, arrivee, "direct"), tour]

    if board.piece_type_at(coup.from_square) == chess.KNIGHT:
        trajet = "lignes"
    else:
        trajet = "direct"

    deplacements = []
    if board.is_capture(coup):
        case_prise = arrivee
        if board.is_en_passant(coup):
            case_prise = arrivee[0] + depart[1]
        deplacements.append((case_prise, place_cimetiere(board), "lignes"))
    deplacements.append((depart, arrivee, trajet))
    return deplacements


def place_cimetiere(board):
    """Prochaine place libre : i1, i2, ... i8, j1, ..."""
    nb_prises = 32 - len(board.piece_map())
    return COLONNES[8 + nb_prises // 8] + str(nb_prises % 8 + 1)


# ---------- Étape 2 : par où passent-elles ? ----------
def position(case):
    """Centre d'une case en mm. Exemple : "e2" -> (225, 75)."""
    colonne = COLONNES.index(case[0])
    ligne = int(case[1]) - 1
    return (colonne + 0.5) * TAILLE_CASE, (ligne + 0.5) * TAILLE_CASE


def calculer_chemin(depart, arrivee, trajet):
    """Liste des points (x, y) par lesquels passe la pièce."""
    x1, y1 = position(depart)
    x2, y2 = position(arrivee)
    if trajet == "direct":
        return [(x1, y1), (x2, y2)]

    demi = TAILLE_CASE / 2
    # Ligne horizontale à côté du départ : vers l'arrivée, ou vers le centre si même rangée
    if y2 > y1 or (y2 == y1 and y1 < 4 * TAILLE_CASE):
        y_ligne = y1 + demi
    else:
        y_ligne = y1 - demi
    # Ligne verticale à côté de l'arrivée
    if x2 > x1:
        x_ligne = x2 - demi
    else:
        x_ligne = x2 + demi
    return [(x1, y1), (x1, y_ligne), (x_ligne, y_ligne), (x_ligne, y2), (x2, y2)]


if __name__ == "__main__":
    board = chess.Board()
    for san in ["e4", "d5", "exd5", "Nf6", "Nf3", "Nxd5", "Bc4", "e6", "O-O"]:
        coup = board.parse_san(san)
        print(san)
        for depart, arrivee, trajet in lister_deplacements(board, coup):
            print("  ", depart, "->", arrivee, calculer_chemin(depart, arrivee, trajet))
        board.push(coup)