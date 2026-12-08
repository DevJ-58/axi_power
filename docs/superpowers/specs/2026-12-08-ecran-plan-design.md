# Écran Plan, morceau 5 (conception)

Choix de Bigflo le 8 décembre 2026 : **tout le contenu de chaque diapo est modifiable** (option 2).
Mise en page : maquette `design/maquette/parcours.html`, section `e-plan`.

## Pourquoi
À la fin de l'analyse (`plan_pret`), l'étudiant doit relire sa soutenance avant l'aperçu : corriger un
texte, supprimer ou déplacer une diapo, choisir une image, et voir d'où vient chaque diapo. Le cahier
des charges le demande (écran 5). Ce qu'il écrit passe les **mêmes contrôles** que l'IA : aucun
chiffre absent de ses pages, aucun texte qui déborde.

## Buts, non-buts, anti-buts
- Buts : voir toutes les diapos par partie avec leur page source ; modifier chaque champ de chaque
  forme ; supprimer ; réordonner dans une partie ; choisir les images parmi celles du document ;
  voir les alertes ; revenir à la proposition d'origine ; valider.
- Non-buts (plus tard) : déplacer une diapo d'une partie à une autre ; ajouter une diapo neuve (elle
  n'aurait pas de source) ; changer la forme d'une diapo ; vignettes d'aperçu (morceau 3c).
- Anti-buts : un chiffre absent du document accepté ; un texte trop long accepté ; une modification
  perdue sans le dire ; un chemin de fichier ou un repère d'anonymisation montré à l'étudiant.

## Approches
- **Retenue : un éditeur générique piloté par une description des formes.** Le serveur décrit chaque
  forme (champs, nombre d'éléments, longueur maximale) en un seul endroit ; le site dessine les champs
  d'après cette description ; le serveur refait tous les contrôles à chaque enregistrement.
- Écartée : 11 éditeurs écrits à la main, un par forme : code répété et contrôles dédoublés côté site.

## Ce qui est construit

### 1. Le plan modifiable : `plan.json`
- Créé à la première lecture de l'écran Plan, à partir de `soutenance.json` (jamais modifié : c'est
  la proposition d'origine). Rôle de fichier `plan`.
- Contient : `version` (entier, +1 à chaque enregistrement), `valide` (bool), et les diapos de
  chaque partie, chacune avec un `id` stable (`d1`, `d2`…), ses champs au format du générateur, ses
  `notes`, ses `pages` (liste, reprise de `analyse.plan.parties[k].diapos[j].pages`) et `bloquee`
  éventuel. Les images sont rangées par **nom de fichier** (`images/…`), jamais par chemin complet.
- Les titres de partie, la conclusion (phrase, bilan, perspectives) et les notes des diapos fixes
  (couverture, sommaire, intercalaires, conclusion) sont aussi modifiables. Les diapos fixes
  (couverture, sommaire, intercalaires, remerciement) sont montrées en lecture seule, sauf leurs notes.
- « Revenir à la proposition » recrée `plan.json` depuis `soutenance.json` (version +1).

### 2. Description des formes (serveur, un seul endroit)
Pour chaque forme : liste des champs, avec type (`texte`, `liste de textes`, `liste d'objets`,
`grille`, `image`, `images`), bornes de nombre (`BORNES` existantes : 2 à 5 puces, 2 à 4 valeurs, 3 à 5
étapes, 2 à 4 images) et longueur maximale (`LIMITES` existantes, en caractères). Exemples :
- `points_cles` : `puces` 2 à 5 × {`titre` ≤ 22, `texte` ≤ 80} ;
- `tableau` : `lignes`, grille ≤ 6 rangées × 5 colonnes, cellules ≤ 24 ; on peut retirer une rangée
  ou une colonne, pas en ajouter ;
- `graphique` : `categories` (≤ 24) et `valeurs` (nombres) en lignes ; `serie` ≤ 30 ; `chiffre`
  {valeur ≤ 10, libellé ≤ 60} facultatif ; on peut retirer une rangée, pas en ajouter ;
- `texte_image` : `texte` ≤ 320 et une `image` ; `galerie` : 2 à 4 `images`. La légende vient du
  document et n'est pas modifiable.
Le titre de chaque diapo ≤ 70. Notes : longueur libre jusqu'à 1 500 caractères.
`GET /api/formes` renvoie cette description au site.

### 3. Contrôles à chaque enregistrement (serveur)
- Champs attendus présents, aucun en trop ; textes non vides (sauf `sous_texte`) ; bornes respectées ;
  longueurs respectées.
- **Chiffres** : chaque nombre contrôlé (règle de `moteur/nombres.py` : les entiers de 1 à 10 sans %
  sont libres) de tous les textes de la diapo, notes comprises, doit être écrit dans le texte de ses
  `pages` (`textes_pages` de l'extrait). Pour la conclusion et les diapos fixes : toutes les pages du
  document. Sinon refus 422 avec le message « Vérifie ce chiffre : 45 %. Il n'est pas écrit dans tes
  pages p. 3-4. »
- Images : seulement des images du document dont la page est dans les pages de la partie.
- Un enregistrement accepté retire `bloquee` de la diapo.
- Refus 409 si la commande n'est pas `plan_pret`, si le plan est déjà validé, ou si `version`
  envoyée ≠ version actuelle (deux onglets : « Ton plan a changé ailleurs. Recharge la page. »).

### 4. Routes
- `GET /api/commandes/{code}/plan` : le plan (diapos, parties, conclusion, fixes), les `alertes`
  (recalculées : chiffres bloqués, doublons, parties manquantes, écart), `version`, `valide`,
  et pour chaque partie la liste des images permises `{nom, page, legende}`. 404 si introuvable ;
  409 si pas encore `plan_pret`.
- `PUT /api/commandes/{code}/plan/diapos/{id}` `{version, diapo}` : remplace une diapo.
- `DELETE /api/commandes/{code}/plan/diapos/{id}?version=` : supprime ; refus si c'est la dernière
  diapo de sa partie (« Une partie garde au moins une diapo. »).
- `PUT /api/commandes/{code}/plan/ordre` `{version, parties: [[ids…]…]}` : même ensemble d'ids par
  partie, seulement réordonnés.
- `PUT /api/commandes/{code}/plan/parties/{k}` (titre), `PUT …/plan/conclusion`, `PUT …/plan/notes-fixes`.
- `POST /api/commandes/{code}/plan/revenir` : revient à la proposition.
- `POST /api/commandes/{code}/plan/valider` : refus 409 tant qu'une diapo est `bloquee` ; sinon
  `valide: true`. La commande reste `plan_pret` (l'aperçu, morceau 3c, la fera avancer).
- `GET /api/commandes/{code}/images/{nom}` : une image de cette commande seulement (nom simple, sans
  `/` ni `..`).
Chaque réponse d'écriture renvoie le plan à jour.

### 5. Écran (site, `/creer/plan`)
- Titre « Vérifie ton plan », chapô de la maquette. Étiquettes : nombre de diapos ; « Tous les chiffres
  retrouvés dans ton document » ou « N diapos à vérifier » ; « N parties introuvables ».
- Gauche : les diapos par partie (ouverture fixe, parties, fin), chaque ligne : poignée, titre, forme,
  page ; les diapos bloquées en rouge. Déplacement par glisser **et** par boutons « Monter /
  Descendre » (clavier).
- Droite : l'éditeur de la diapo choisie, champs dessinés d'après la description, compteur
  « 42 / 80 » sous chaque champ, « D'où ça vient : page N », notes, choix d'images (vignettes du
  document), boutons « Enregistrer » et « Supprimer cette diapo » (confirmation). Le message d'erreur
  du serveur s'affiche sous le champ concerné.
- Quitter une diapo modifiée sans l'enregistrer : « Tu as des changements non enregistrés »
  (Enregistrer / Abandonner).
- Alertes en tête : parties absentes (« On ne l'invente pas »), doublons, écart.
- « Valider et voir l'aperçu » : désactivé tant qu'une diapo est bloquée (avec la raison) ; mène à
  `/creer/apercu` (« en construction » jusqu'au morceau 3c). « Revenir à la proposition » avec
  confirmation.
- Téléphone : la liste puis l'éditeur en dessous (comme la maquette).

### 6. Précisions (choix de Claude après relecture)
- **Pages du contrôle des chiffres** : exactement la même règle que le moteur (`_pages_source` : les
  pages de la diapo **et la page suivante**), pour qu'une diapo acceptée à l'analyse reste acceptée
  telle quelle. Le message cite les pages de la diapo. Tous les textes sont contrôlés (cellules,
  catégories, série, chiffre, notes) ; les `valeurs` d'un graphique sont des nombres comparés après la
  normalisation de `moteur/nombres.py` (45.0 ↔ « 45 % », « 1 250 »).
- **Diapos d'origine** : à la création de `plan.json`, chaque diapo garde son `bloquee` d'origine ;
  une diapo d'origine non bloquée est acceptée telle quelle à l'enregistrement. Supprimer une diapo
  bloquée retire son blocage du plan.
- **Validation réversible** : tant que la commande n'est pas payée, « Modifier mon plan » (depuis
  l'aperçu ou un retour sur `/creer/plan`) remet `valide: false` ; toute écriture sur un plan validé
  est d'abord refusée (409) jusqu'à cette réouverture explicite (`POST …/plan/rouvrir`).
- **Ce que liront l'aperçu et le générateur (3c)** : une fonction `soutenance_finale(soutenance,
  plan)` construit le fichier du générateur : `soutenance.json` (meta, palette, polices, trame,
  merci) + parties, conclusion et notes de `plan.json`, chemins d'images recomposés depuis les noms,
  `source` recalculé depuis `pages`, et les clés `id`, `pages`, `bloquee` retirées. Construite et
  testée dans ce morceau (le générateur doit l'accepter : `verifier` de `generateur/construire.py`).
- **Images permises** : les images du document (blocs `image` de l'extrait, légende = bloc légende
  rattaché) dont la page est dans la **plage de pages de la partie** (`analyse.plan.parties[k].pages`),
  plus l'image déjà choisie par l'IA si elle est hors plage.
- **Limites hors `LIMITES`** : titre de partie ≤ 70, accroche ≤ 120, phrase de conclusion ≤ 150,
  bilan et perspectives : 0 à 4 éléments de ≤ 80 chacun. Le morceau 3c pourra les resserrer après
  mesure au rendu.
- **Tableau** : cellules modifiables (≤ 24) ; on peut retirer une rangée ou une colonne, jamais la
  rangée d'en-tête ; minimum 1 rangée de données et 2 colonnes. **Graphique** : retirer une rangée
  retire sa catégorie et sa valeur ensemble ; minimum 2 rangées ; catégories et valeurs modifiables.
- **Alertes** : recalculées à chaque lecture depuis `plan.json` et adressées par `id` de diapo :
  chiffres bloqués, doublons (même règle que le moteur). Parties manquantes et écart restent ceux de
  l'analyse (l'écart dit ce que le document permet, pas ce que l'étudiant garde).

## Ce qui est laissé au constructeur
Noms internes, découpage des fichiers, bibliothèque de glisser-déposer (ou HTML natif), forme exacte
des messages d'erreur par champ.
