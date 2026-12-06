# Logo axi_power : guide d'usage

**L'idée :** le « a » d'axi_power est un anneau avec un point au centre. On peut y voir
une cible, un œil qui lit, un bouton « on ». Le point rouge revient sur le « i » du mot,
et le tiret bas rouge rappelle le nom tel qu'on le tape.

Tout est dessiné en formes géométriques (anneaux, barres, arcs) : aucune police n'est
utilisée, donc aucune licence de police à respecter. Pour modifier le dessin :
`python construire_logo.py` réécrit tous les SVG.

## Les versions

| Fichier | Usage |
|---|---|
| `horizontal-couleur.svg` | Version principale : en-tête du site, documents, factures |
| `empile-couleur.svg` | Formats carrés ou étroits : affiche, profil, écran de chargement |
| `symbole-couleur.svg` | Seul : avatar, filigrane, objet 3D de la vidéo |
| `symbole-petit.svg` | Sous 48 px : trou plus ouvert, traits plus épais (sert au favicon) |
| `mot-*.svg` | Le mot seul, quand le symbole est déjà visible ailleurs |
| `*-inverse.svg` | Sur fond noir ou très sombre (mot blanc, accents rouges) |
| `*-noir.svg` / `*-blanc.svg` | Une seule couleur : tampon, gravure, sur photo, sur fond rouge |
| `png/` | Les mêmes en PNG transparent, pour les outils qui ne lisent pas le SVG |
| `favicon.*`, `icon-*.png`, `maskable-512.png`, `apple-touch-icon.png`, `site.webmanifest` | Icônes du site ; coller `head-snippet.html` dans le `<head>` |

## Couleurs

| Nom | HEX | RGB | Rôle |
|---|---|---|---|
| Rouge axi | `#C8121F` | 200, 18, 31 | Symbole, point du i, tiret bas |
| Noir encre | `#141010` | 20, 16, 16 | Mot sur fond clair, fonds sombres |
| Blanc | `#FFFFFF` | 255, 255, 255 | Fonds clairs, mot sur fond sombre |

CMJN approximatif du rouge pour l'imprimeur : 0 / 95 / 90 / 15 (à valider sur épreuve).
Le rouge sur blanc a un contraste de 5,9:1 et le blanc sur rouge aussi : lisible dans les deux sens.

## Zone de protection et tailles minimales

- Autour du logo, laisser vide au moins **la largeur du trou de l'anneau** (environ un tiers
  de la hauteur du symbole). Aucun texte, bord ou image dans cette zone.
- Horizontal : au moins **120 px** de large à l'écran, **30 mm** imprimé.
- Symbole seul : au moins **24 px** ; en dessous, utiliser `symbole-petit.svg` (jusqu'à 16 px).

## Fonds autorisés

- Blanc ou rose très pâle : version couleur.
- Noir ou photo sombre : version inverse.
- Fond rouge : version blanche uniquement.
- Photo chargée ou claire : poser le logo sur un bandeau uni, jamais directement sur les détails.

## À ne pas faire

- Changer les couleurs, ajouter un dégradé, une ombre ou un contour.
- Étirer, pencher, tourner le logo ou le symbole.
- Réécrire le mot avec une police : il est dessiné, pas tapé.
- Déplacer le symbole par rapport au mot, ou changer leur rapport de taille.
- Mettre le symbole rouge sur un fond rouge ou sur un fond trop chargé.
- Enlever le tiret bas ou le remplacer par un espace.

## Points ouverts

- Aucune recherche d'antériorité de marque n'a été faite : avant de déposer la marque,
  faire une recherche à l'OAPI (marques en Côte d'Ivoire) et une recherche d'image inversée.
- Le CMJN est une estimation : demander une épreuve à l'imprimeur.
