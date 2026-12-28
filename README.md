# M.A.E.L. – Échiquier connecté

Échiquier physique relié à [Lichess](https://lichess.org) : les pièces sont déplacées par un électroaimant monté sur deux axes motorisés, et tout se pilote depuis une interface web.

Projet étudiant UTT, semestre A26.

## Fonctionnement général

```
Navigateur ──> Raspberry Pi (Flask) ──USB, G-code──> Arduino Uno (GRBL) ──> moteurs X/Y + aimant
                     │
                     └──> API Lichess
```

- **Le Raspberry Pi** gère l'interface, Lichess, les règles des échecs et le calcul des trajets.
- **L'Arduino** exécute les mouvements. Il ne contient aucun code maison, seulement le firmware [GRBL](https://github.com/gnea/grbl).

### Le trajet d'un coup

1. **Une source donne les coups** un par un : un fichier PGN (démo) ou une partie Lichess.
2. **`lister_deplacements`** traduit le coup en pièces à bouger. Une prise donne deux déplacements : la pièce prise va au cimetière, puis l'autre avance.
3. **`calculer_chemin`** donne les points de passage en mm. Le trajet est soit direct, soit sur les lignes entre les cases (cavalier, tour du roque, pièces prises).
4. **`Arduino.jouer_coup`** envoie le G-code : aller sous la pièce, aimant allumé (`M8`), suivre les points, aimant éteint (`M9`).

La lecture se fait dans un thread, pour ne pas bloquer le site. Une seule partie à la fois peut être jouée sur le plateau.

### Organisation du code

| Fichier | Rôle |
|---|---|
| `app.py` | Routes Flask |
| `assets/config_plateau.py` | **Réglages du plateau** (taille des cases, vitesse, port de l'Arduino) |
| `assets/mouvements.py` | Coup d'échecs → déplacements → points en mm |
| `assets/arduino.py` | Liaison série avec GRBL |
| `assets/lecteur.py` | Joue une suite de coups sur le plateau (démo ou Lichess) |
| `assets/flux_lichess.py` | Connexion à une partie Lichess, partagée entre la page web et le plateau |
| `assets/lichess_api_functions.py` | Appels à l'API Lichess |
| `assets/gestion_client.py`, `gestion_env.py` | Connexion au compte, token enregistré dans `.env` |
| `assets/fichiers_pgn/` | Parties de démonstration |
| `templates/`, `static/` | Pages web |

> Lichess n'accepte qu'un seul flux par partie : en ouvrir un deuxième coupe le premier. Il faut donc toujours passer par `flux_lichess.py`.

## Lancer en local (Windows)

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

L'interface est sur http://localhost. Si l'Arduino n'est pas sur `COM3`, changer le port dans `assets/config_plateau.py`. Le token Lichess se saisit dans les paramètres ; la page Documentation explique comment le créer.

**Sans Arduino :** mettre `PORT_ARDUINO = None` à la fin de `config_plateau.py`. Les commandes s'affichent dans le terminal sans rien faire bouger.

**Tester sans l'interface :**

```
python -m assets.mouvements    # affiche les trajets calculés
python -m assets.arduino       # joue quelques coups sur les moteurs
```

## Préparer l'Arduino

1. Copier le sous-dossier `grbl` du [dépôt GRBL](https://github.com/gnea/grbl) dans `Documents/Arduino/libraries/`.
2. Dans l'IDE Arduino, ouvrir **Exemples → grbl → grblUpload** et téléverser sur l'Uno. La configuration d'origine convient : un moteur par axe.
3. Dans le moniteur série (115200 bauds, « Nouvelle ligne »), envoyer une ligne à la fois :

```
$RST=$
$100=160
$101=160
$110=3000
$111=3000
$120=200
$121=200
```

| Réglage | Signification |
|---|---|
| `$100`, `$101` | Pas par mm en X et Y |
| `$110`, `$111` | Vitesse maximale (mm/min) |
| `$120`, `$121` | Accélération (mm/s²) |

Calcul des pas par mm : moteur 0,9° en 1/16 de pas = 6400 impulsions par tour ; poulie 20 dents et courroie au pas de 2 mm = 40 mm par tour ; 6400 / 40 = **160**. La poulie et la courroie restent à confirmer sur la vraie mécanique.

Les réglages sont conservés dans l'Arduino, même débranché.

## Branchements

![Schéma des branchements](assets/documentation/images/branchements.svg)

| De | Vers | Remarque |
|---|---|---|
| Alimentation 24 V (+) | Fusible, puis CNC Shield et les 2 convertisseurs | Jamais sur la prise jack de l'Arduino |
| Alimentation 24 V (−) | CNC Shield et les 2 convertisseurs | Toutes les masses sont reliées |
| Convertisseur 24 → 5 V | Prise micro-USB du Raspberry Pi | À régler à 5,1 V au multimètre **avant** de brancher le Pi |
| Convertisseur 24 → 12 V | VIN et GND du module MOSFET | |
| `CoolEn` (A3) du shield | SIG du module MOSFET | Commandes `M8` et `M9` |
| V+ et V− du module MOSFET | Électroaimant | Diode 1N4007 en parallèle, bague côté V+ |
| Drivers A4988 X et Y | Moteurs X et Y | 3 cavaliers sous chaque driver (1/16 de pas) |
| Raspberry Pi (USB) | Arduino Uno | Données et alimentation de l'Arduino |

> ⚠️ Couper le 24 V avant de brancher ou débrancher un moteur ou un driver, sinon le driver peut griller.
>
> ⚠️ L'électroaimant chauffe : ne pas le laisser allumé plus d'une à deux minutes.

## Déployer sur le Raspberry Pi

Dans la suite, le nom d'hôte et l'utilisateur du Pi s'appellent tous les deux `mael`. Ils se choisissent dans Raspberry Pi Imager au moment de préparer la carte SD. Le nom d'hôte peut aussi se changer ensuite avec `sudo raspi-config` (System Options → Hostname).

### 1. Installer les outils

```bash
sudo apt update
sudo apt install -y git python3-venv
sudo usermod -aG dialout mael    # accès au port série de l'Arduino
sudo reboot
```

### 2. Récupérer le projet

```bash
mkdir ~/chessboard
cd ~/chessboard
git clone https://github.com/LeNonante/PE_Echiquier.git .
```

### 3. Installer les dépendances

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 4. Vérifier l'Arduino

Le brancher en USB, puis :

```bash
ls /dev/ttyACM* /dev/ttyUSB*
```

Le port attendu est `/dev/ttyACM0`. Certains clones d'Arduino apparaissent en `/dev/ttyUSB0` : dans ce cas, le modifier dans `assets/config_plateau.py`.

Tester ensuite les moteurs, avec le 24 V branché :

```bash
python -m assets.arduino
```

### 5. Lancer l'app au démarrage

```bash
sudo nano /etc/systemd/system/chessboard.service
```

```ini
[Unit]
Description=Chessboard Flask app
Wants=network-online.target
After=network-online.target

[Service]
User=mael
WorkingDirectory=/home/mael/chessboard
ExecStart=/home/mael/chessboard/venv/bin/python app.py
Environment=PYTHONUNBUFFERED=1
AmbientCapabilities=CAP_NET_BIND_SERVICE
KillSignal=SIGINT
Restart=on-failure
RestartSec=3

[Install]
WantedBy=multi-user.target
```

- `AmbientCapabilities` autorise le port 80 sans lancer l'app en root.
- `KillSignal=SIGINT` coupe l'aimant et les moteurs quand le service s'arrête.
- `PYTHONUNBUFFERED` affiche les logs tout de suite.

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now chessboard.service
```

### 6. Configurer Lichess

Ouvrir http://mael.local depuis un appareil du même réseau, puis saisir le token dans les paramètres. Il est enregistré dans `.env`, qui n'est pas sur GitHub.

### Commandes utiles

```bash
sudo systemctl status chessboard      # l'app tourne-t-elle ?
journalctl -u chessboard -f           # voir les logs en direct
sudo systemctl restart chessboard     # redémarrer l'app
```

Pour mettre à jour le projet :

```bash
cd ~/chessboard
git pull
venv/bin/pip install -r requirements.txt
sudo systemctl restart chessboard
```

## Quand le vrai plateau sera monté

1. Mesurer une case et modifier `TAILLE_CASE`. Tous les trajets en dépendent.
2. Demander un déplacement de 100 mm, mesurer, et corriger `$100` et `$101` si besoin.
3. Placer le chariot au **coin extérieur de a1** avant de lancer l'app : c'est le point (0, 0).
4. Baisser `VITESSE` si les pièces décrochent.
5. Ajouter deux fins de course (D9 pour X, D10 pour Y). Il faudra alors adapter `HOMING_CYCLE` dans le `config.h` de GRBL, activer `$22=1` et envoyer `$H` au démarrage.

**Contraintes mécaniques**, pour des cases de 50 mm :
- course du chariot : 575 mm en X (plateau + 4 colonnes de cimetière à droite) et 375 mm en Y ;
- socle des pièces : moins de 25 mm de diamètre.

## Limites actuelles

- **Pas de structure mécanique :** les mouvements ont été testés moteurs à vide.
- **Pas de détection des pièces :** le plateau suppose que tout est en position de départ et rejoue toujours la partie depuis le premier coup.
- **Les coups se jouent sur le site ou l'appli Lichess**, pas encore depuis l'interface.
- **Promotion :** le pion n'est pas remplacé, il faut le changer à la main.
- **Coup annulé sur Lichess :** non géré, le plateau s'arrête avec une erreur.
- L'interface a besoin d'internet, même pour les démos (polices et Tailwind chargés en ligne).

## En cas de problème

| Symptôme | Solution |
|---|---|
| `Accès refusé` sur le port série | Fermer l'IDE Arduino ou l'autre programme qui utilise le port |
| `Permission denied: /dev/ttyACM0` | Ajouter l'utilisateur au groupe `dialout`, puis redémarrer |
| `could not open port` | Vérifier le câble USB et `PORT_ARDUINO` |
| http://mael.local ne répond pas | Vérifier que l'appareil est sur le même réseau, sinon utiliser l'adresse IP du Pi (`hostname -I`) |
| Les commandes défilent mais rien ne tourne | Vérifier le 24 V et les drivers |
| Un moteur vibre ou saute | Régler la vis du driver et vérifier les 3 cavaliers |
| Rien ne bouge sur une partie Lichess | Normal tant qu'aucun coup n'a été joué ; sinon, regarder les logs |