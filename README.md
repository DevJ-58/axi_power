# axi_power — générateur de soutenances

Étape 1 : un fichier JSON qui décrit une soutenance devient un PowerPoint `.pptx`
modifiable, avec Morph, des transitions variées, des animations et des objets 3D.

## Installer (une fois)

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

`ffmpeg` sert seulement aux diapos vidéo (image d'affiche). Microsoft PowerPoint
sert au rendu des diapos en images (Windows).

## Générer l'exemple

```powershell
.venv\Scripts\python outils\preparer_exemple.py
.venv\Scripts\python -m generateur.construire exemples\soutenance_exemple.json sortie\exemple.pptx
powershell -ExecutionPolicy Bypass -File outils\rendre.ps1 sortie\exemple.pptx sortie\rendu
.venv\Scripts\python outils\planches.py sortie\rendu sortie\planches
```

La commande `construire` affiche un contrôle : nombre de diapos, transitions,
effets, zones visitées par chaque objet 3D. Elle s'arrête avec un message clair
si un texte ne tient pas, au lieu de le laisser déborder.

Tests : `.venv\Scripts\python -m pytest -q`

## Le JSON

- `palette` : 3 couleurs au maximum (`fond`, `principal`, `fonce`). Elles sont
  écrites dans le thème du fichier : changer de palette dans PowerPoint ne casse rien.
- `polices` : `titres` et `texte` (par défaut Syne et Manrope, licence OFL).
- `meta` : `titre` (obligatoire), `type`, `filiere`, `auteur`, `encadreur`, `ecole`, `logo`, `mention`.
- `parties` : 1 à 7 parties, chacune avec `titre`, `accroche` et `diapos`.
- `conclusion` : `phrase`, `bilan`, `perspectives`. `merci` : `texte`, `sous_texte`.

Types de diapos et champs :

| type | champs |
|---|---|
| `points_cles` | `titre`, `puces` (textes, ou objets `titre` + `texte`) ; au-delà de 5, coupé en deux diapos |
| `chiffres_cles` | `titre`, `valeurs` (2 à 4 : `valeur`, `libelle`) |
| `texte_image` | `titre`, `texte`, `image` (facultative), `legende` |
| `galerie` | `titre`, `images` (2 à 4 : `image`, `legende`) |
| `tableau` | `titre`, `lignes` (la première est l'en-tête) |
| `graphique` | `titre`, `forme` (`barres`, `colonnes`, `ligne`, `anneau`), `categories`, `valeurs`, `chiffre` |
| `processus` / `cycle` | `titre`, `etapes` (3 à 5) |
| `avant_apres` | `titre`, `avant` et `apres` (`titre`, `points`) |
| `question` | `texte`, `sous_texte` |
| `video` | `titre`, `video` (.mp4), `texte`, `legende` |

Chaque diapo accepte `notes` (notes de l'orateur) et `source` (page du document).
Le nombre de diapos suit le contenu : rien n'est ajouté pour atteindre un total.

## Choix techniques

- **Morph et les anciens PowerPoint** : chaque transition est écrite avec un repli
  (`AlternateContent`). PowerPoint 2019, 2021 et 365 jouent Morph ; PowerPoint
  2013/2016, LibreOffice et Google Slides jouent une transition classique proche.
- **Aucun débordement** : les textes sont mesurés avec les vraies polices
  (dossier `polices/`) avant d'être posés ; la taille baisse jusqu'au minimum
  (16 pt pour le corps), sinon la génération s'arrête et dit quel texte raccourcir.
- **Objets 3D** : calculés par le programme aux couleurs de la palette (aucun droit
  de tiers), placés sur une grille 3 x 3 sans jamais toucher un texte, sans rester
  deux diapos de suite dans la même zone.

## Dossiers

- `generateur/` : le code. `exemples/` : l'exemple fictif et ses médias calculés.
- `outils/` : préparation de l'exemple, rendu en images, planches de relecture.
- `sortie/` et `cache/` : fichiers générés, jamais commités.
- Jamais dans le dépôt : documents d'étudiants, vidéos de tiers, clés (`.env`).
