# Vidéo du site pilotée par le défilement : scénario (à valider)

## Principe
Le visiteur ne regarde pas une page qui contient une vidéo : il est dans la présentation.
Chaque cran de défilement avance ou recule la vidéo image par image. La vidéo est une
présentation PowerPoint construite dans le style Story (soie rouge sombre, objets 3D rouges
brillants, titres Anton, panneaux de verre, rupture vers le clair), avec Morph, puis exportée
en vidéo par PowerPoint.

## Chaîne de fabrication
1. `python build.py` : construit `site.pptx` (12 plans, Morph entre chacun, avance automatique).
2. PowerPoint exporte la vidéo (1920 x 1080, 30 images/s).
3. ffmpeg découpe la vidéo en images WebP : environ 360 images en 1600 px pour l'ordinateur,
   la même suite en 800 px pour le téléphone.
4. Le site dessine l'image qui correspond au défilement dans un `<canvas>` (GSAP ScrollTrigger + Lenis).
   Les textes importants sont aussi en HTML par-dessus : lisibles, traduisibles, cliquables.
   Les images se chargent progressivement : le premier plan d'abord, le reste ensuite.

## Les 12 plans (environ 36 s de vidéo, environ 9 écrans de défilement)
| # | Plan | Ce qu'on voit | Texte en HTML par-dessus | Transition |
|---|---|---|---|---|
| 1 | Graine | Noir, une lueur rouge minuscule au centre | - | ouverture |
| 2 | Le logo | L'anneau (ou la piste choisie) se déploie en 3D dans la soie rouge | « axi_power » | Morph |
| 3 | Le document | Une page de mémoire flotte, l'anneau tourne autour | « Ton mémoire devient ta soutenance. » + bouton Envoyer | Morph |
| 4 | La lecture | Gros plan : une ligne rouge parcourt la page, les blocs s'allument | « On lit chaque titre, chaque tableau, chaque chiffre. » | Morph (plan rapproché) |
| 5 | Les sources | Étiquettes « p. 4 », « p. 12 » qui se détachent des blocs | « Chaque idée garde sa page source. » | Morph |
| 6 | Le dépli | La page se plie et s'ouvre en 6 diapos en verre qui se dispersent dans l'espace | « Ton document se déplie en diapositives. » | Morph long (1,8 s) |
| 7 | Le plan | Les diapos s'alignent en colonne, une case « absente du document » clignote | « Tu vérifies le plan. Rien n'est inventé. » | Morph |
| 8 | Rupture vers le clair | La soie devient blanche, sphères rouges, aperçu filigrané géant | « Tu vois l'aperçu avant de payer. » | Morph long (1,8 s) |
| 9 | Paiement | Quatre pastilles de verre (Wave, Orange Money, MTN, carte) en orbite | « Tu paies quand tu es convaincu. » | Morph |
| 10 | Livraison | Le fichier .pptx tombe, les notes et les questions du jury s'empilent | « PowerPoint modifiable, notes, questions du jury. » | Morph |
| 11 | Le prix | « 3 000 F » géant en Anton, l'anneau passe derrière | « À partir de 3 000 F. » | Morph |
| 12 | Retour au noir | La soie redevient rouge, l'anneau revient à la pose du plan 2 | Bouton « Envoyer mon document » | Morph |

Le dernier plan reprend l'image du début : la boucle du récit est fermée. Après la vidéo,
la page continue en HTML classique : templates, tarifs détaillés, FAQ, pied de page.

## Règles reprises de la compétence
- Trois couleurs : rouge #C8121F, noir #141010, blanc. Le rose pâle seulement en lumière.
- Les objets 3D visitent toute la grille (haut, bas, coins, centre), jamais seulement gauche et droite.
- Au moins un plan très rapproché (plan 4) et une rupture claire au milieu (plan 8).
- Aucun texte de la vidéo sous un objet 3D ; les textes HTML ne recouvrent jamais l'objet principal.

## Poids et performance (objectif Lighthouse mobile 80)
- Ordinateur : environ 360 images x 45 Ko, soit environ 16 Mo, chargées après le premier écran.
- Téléphone : environ 360 images x 15 Ko, soit environ 5 Mo.
- Si le système demande moins d'animations : une seule image par plan, sans défilement piloté.
