# Écran 3 « Choisis ton style » : conception (courte)

Validé par Bigflo le 6 décembre 2026 (approche A : l'écran style maintenant, le moteur d'analyse ensuite).

## Pourquoi
Troisième écran du parcours (spec système, partie 3) : l'étudiant choisit le template, la palette et
le nombre de diapos. Ces choix guideront le moteur d'analyse et le générateur. Le moteur n'existe
pas encore : « Lancer l'analyse » enregistre les choix et mène à un écran 4 « en construction ».

## Approches
- **A, retenue :** l'écran 3 complet maintenant, branché sur le serveur ; le moteur d'analyse ensuite,
  puis le plan, puis l'aperçu et le paiement. Chaque écran marche vraiment.
- **B, écartée :** les trois écrans en façade avec l'exemple fictif. Plus rapide à voir, mais afficherait
  un faux plan et un faux paiement, à refaire ensuite.

## Ce que fait l'écran (textes de la maquette `design/maquette/parcours.html`, section `e-style`)
- **Template :** Sève choisissable. Monolithe et Orbite visibles, grisés, mention « Bientôt » : ils ne
  sont pas encore construits. Images : `d04.jpg`, `r24.jpg`, `b04.jpg` (déjà dans `site/public/medias`).
- **Couleurs :** trois palettes (fond toujours blanc `#FFFFFF`) :
  - Rouge : principal `#C8121F`, foncé `#141010`
  - Vert : principal `#0A9D52`, foncé `#06331D` (celle de Sève aujourd'hui, choisie par défaut)
  - Bleu : principal `#2F4BD8`, foncé `#0E1630`
- **Nombre de diapos :** curseur de 8 à 30. Recommandation selon la durée choisie à l'écran 2 :
  10 min → 14, 15 min → 20, 20 min → 25, 30 min → 30. Règle **provisoire** (maquette), dans une seule
  constante. Tant que l'étudiant n'a pas touché le curseur, il suit la recommandation.
  Phrase : « Pour {durée} minutes, on conseille environ {n} diapos. Si ton document ne suffit pas, on
  te le dira au lieu de remplir. »
- **Fiche :** les lignes Template et Diapos se remplissent.
- **Lancer l'analyse :** envoie les choix au serveur ; en cas de succès, écran 4 « en construction ».
  **Retour :** écran 2. Un brouillon reste dans l'onglet (rafraîchissement sans perte).

## Serveur
- Migration `0004_style` : colonnes `template` (texte, 20), `palette` (texte, 10), `nb_diapos` (entier).
- `PUT /api/commandes/{code}/style`, corps JSON `{template, palette, nb_diapos}`.
  - 404 code inconnu ; 409 commande fermée (mêmes règles et messages que l'écran 2), ou informations
    pas encore enregistrées : « Remplis d'abord tes informations. Reviens à l'étape 2. » ;
  - 422 `{erreurs}` champ par champ : template inconnu « Choisis un template. », template pas encore
    prêt « Ce template arrive bientôt. », palette « Choisis une palette. », nombre « Choisis entre 8 et
    30 diapos. » ;
  - 200 `{enregistre: true}`.
- Les couleurs de chaque palette vivent côté serveur (le navigateur n'envoie qu'un nom) : le
  générateur les lira plus tard.

## Non-objectifs
Monolithe et Orbite ; le moteur d'analyse ; le contrôle « document trop court pour N diapos » (il
viendra avec le moteur).

## Laissé au constructeur
Le détail du CSS (reprendre les classes de la maquette), la forme du brouillon.
