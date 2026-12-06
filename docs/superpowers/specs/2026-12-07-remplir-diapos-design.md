# Moteur d'analyse, morceau 3a : remplir les diapos (conception)

Décidé avec Bigflo le 7 décembre 2026 : le morceau 3 est coupé en **3a** (remplir les diapos, notes
de l'orateur, contrôles), **3b** (questions du jury avec pistes, pour la livraison) et **3c**
(trame courte dans le générateur, fabrication du .pptx, avec l'aperçu). Notes de l'orateur = **un
texte à dire**, calé sur la durée. **Un appel à l'IA par partie**, formes permises fixées par le code.
L'écran d'analyse (morceau 4) vient juste après 3a.

## Pourquoi
Le morceau 2 donne un plan : des titres de diapos avec leurs pages. Il faut maintenant le contenu
de chaque diapo, sous une forme que le générateur sait déjà afficher, sans rien inventer, et les
notes que l'étudiant lira pour répéter. Le résultat est **le JSON que le générateur lit déjà**
(`exemples/soutenance_exemple.json`), plus une liste d'alertes pour l'écran Plan.

## Approches
- **1, retenue : un appel par partie.** L'IA voit toute la partie (pas de doublons entre voisines) ;
  7 appels au plus ; le code fixe les formes permises d'après le contenu réel de la partie.
- 2, écartée : un appel par diapo (jusqu'à 26 appels, doublons entre diapos).
- 3, écartée : le code choisit la forme et l'IA remplit (résultat rigide).

## Ce qui est construit

### 1. Enchaînement
- Dans `moteur/analyse.py`, après le plan (morceau 2), chaque passage remplit **une partie** du plan
  (unité `r{k}`, rangée dans `analyse.partiel.json` comme les résumés). Quand toutes sont remplies,
  le code assemble `soutenance.json` (Fichier rôle `soutenance`, 7 jours), ajoute `alertes` à
  `analyse.json`, et la commande passe **`plan_pret`**.
- Quota, pannes, une seule chaîne par commande : mêmes règles qu'au morceau 2.
- **Un dernier appel, « fixes »** *(choix du constructeur)* : les notes des diapos sans contenu à
  remplir — couverture (présentation du sujet), sommaire, chaque intercalaire (une phrase de
  transition), les diapos de conclusion — à partir du plan et des idées résumées. Les notes sont
  rangées dans `soutenance.json` (`conclusion.notes`, `notes_fixes` : `couverture`, `sommaire`,
  `intercalaires[k]`) ; le générateur les posera au morceau 3c. Ouverture et remerciement : pas de
  notes. Total : 7 appels au plus pour les parties, plus 1.
- **Empreinte** *(choix du constructeur)* : chaque unité `r{k}` garde l'empreinte de sa partie du
  plan (titres, pages, nombre de diapos). Si le plan change plus tard (écran Plan), l'unité est
  refaite au lieu d'être assemblée avec un plan différent.

### 2. Ce que l'IA reçoit pour une partie
- Le texte (anonymisé, chaque bloc avec sa page) des pages citées par les diapos de la partie,
  **15 000 mots au plus** (sinon seulement les pages citées par chaque diapo ; si c'est encore trop,
  chaque page est raccourcie à parts égales).
- Les diapos du plan : titre et pages. Le titre peut être reformulé légèrement, pas changé d'idée.
- Les **formes permises** pour cette partie, et pour chacune ses règles (§3).
- La liste des tableaux de la partie (identifiant, page, première ligne) et des images (identifiant,
  page, légende du document s'il y en a une).
- Le budget des notes *(choix du constructeur)* : la durée est partagée entre les diapos **parlées**,
  avec un poids par diapo — contenu 1, conclusion 1 chacune, couverture 0,5, sommaire 0,5,
  intercalaire 0,25, ouverture et remerciement 0 — à environ 130 mots par minute. Exemple : 15 min,
  trame courte de 20 diapos (16 de contenu, couverture, sommaire, 1 conclusion) : 18 poids, donc
  50 s et environ 110 mots par diapo de contenu. La langue de la commande.

### 3. Formes permises (décidées par le code)
| Forme | Permise si | Contenu demandé à l'IA |
|---|---|---|
| `points_cles` | toujours | 2 à 5 puces `{titre, texte}` (jamais plus de 5 : le générateur couperait la diapo) |
| `chiffres_cles` | la partie contient au moins 2 nombres | 2 à 4 `{valeur, libelle}` |
| `processus` | toujours | 3 à 5 étapes `{titre, texte}` |
| `cycle` | toujours | 3 à 5 étapes (texte court) |
| `avant_apres` | toujours | `avant` et `apres` : `{titre, points[2-4]}` |
| `question` | une phrase finissant par « ? » existe dans la partie | `texte` = cette phrase recopiée, `sous_texte` court |
| `tableau` | la partie a un tableau | identifiant du tableau + numéros des rangées et colonnes gardées (6 × 5 au plus, la première rangée toujours gardée) ; **le code recopie les cellules** |
| `graphique` | un tableau de la partie a une colonne de nombres (chaque cellule : un nombre, avec au plus `%` ou une unité collée) | identifiant, colonne des catégories, colonne des valeurs, `forme` (`barres`, `colonnes`, `ligne`, `anneau` — `anneau` seulement si toutes les valeurs sont positives) ; **le code lit les nombres dans le tableau** ; `chiffre` facultatif |
| `texte_image` | la partie a une image | identifiant de l'image + `texte` ; **la légende est celle du document, ou aucune** |
| `galerie` | la partie a au moins 2 images | 2 à 4 identifiants |
`video` n'est jamais proposée. Chaque diapo reçoit aussi `notes` (le texte à dire) et `source`
(« p. 12 », calculé par le code depuis ses pages).

### 4. Contrôles du code (réponse redemandée, dans les 3 essais de `demander`)
- Exactement les diapos du plan, dans l'ordre ; formes permises seulement ; nombres d'éléments
  dans les bornes ; identifiants de tableau et d'image qui existent dans la partie.
- **Longueurs** : une limite de caractères par champ (titre, puce, libellé, cellule, texte…),
  donnée à l'IA et vérifiée **après remplacement des repères par les vrais noms** (un nom long ne
  fait pas déborder) ; valeurs mesurées avec le générateur et les polices de Sève.
- **Notes** : entre 50 % et 150 % du budget de mots.
- Aucun repère `[E-MAIL]` ou `[TÉLÉPHONE]` dans une diapo ou une note.
- **Chiffres** : tout nombre écrit dans une diapo ou ses notes doit figurer dans le texte de ses
  pages (ou de la page suivante, un paragraphe pouvant chevaucher deux pages). Règle de comparaison
  *(choix du constructeur)* : on repère les suites de chiffres (avec espaces, points ou virgules
  internes), on retire les espaces et on lit la virgule comme un point, des deux côtés ; `40 %` et
  `40%` sont égaux. Ne sont pas contrôlés : les entiers de 1 à 10 sans `%` (« 3 étapes »), le champ
  `source`, les nombres dans les repères. Un nombre calculé par l'IA (un total, un écart) compte
  comme inventé : la consigne lui interdit de calculer. Pour les notes des diapos fixes, la
  comparaison se fait avec tout le document. Aux 2 premiers essais, un nombre absent fait redemander ; au 3e, la réponse est
  acceptée et la diapo est **bloquée** (`bloquee: {"raison": "chiffre_inconnu", "nombres": [...]}`
  et une alerte) : l'étudiant la
  corrigera à l'écran Plan. Une analyse n'échoue jamais pour un seul chiffre.

### 5. Contrôles après coup (alertes, sans redemander)
- **Doublons** : deux diapos dont les textes se ressemblent à 80 % ou plus (comparaison simple,
  sans IA) → alerte `doublon`.
- Reprises du morceau 2 : `manquantes` et `ecart`.
- Chaque alerte : `{type, diapo (partie, rang) ou null, message}` en français simple.

### 6. Assemblage de `soutenance.json`
- `langue`, `palette` (couleurs de `PALETTES[commande.palette]`), `polices` de Sève
  (`Syne`, `Manrope`), `trame` (`complete` ou `courte`).
- `meta` : `titre` = thème de l'écran 2 ; `titre_court` coupé au mot, 28 caractères au plus ;
  `auteur`, `ecole`, `encadreur` de la commande ; `type` selon le type de document et la langue
  (« Soutenance de mémoire », « Rapport de stage »…) ; `logo` = le logo de l'écran 2 s'il existe ;
  pas de `filiere` ni de `mention` (non demandées à l'étudiant) ; `merci` vide.
- `parties` et `conclusion` du plan avec leur contenu ; les repères sont remplacés par les vrais
  noms (`reinjecter` avec la `table`) **à ce moment seulement** ; images en chemins absolus
  (dossier `images` de l'extraction + `Bloc.image`), effacées au bout de 7 jours comme le reste.
- Les diapos bloquées restent dans le fichier avec `bloquee: true` (l'écran Plan les montrera).

## Non-objectifs
Questions du jury (3b) ; trame courte dans le générateur, fabrication du .pptx et des images
d'aperçu, retour des textes trop longs mesurés au rendu (3c) ; écran d'analyse (4) ; écran Plan.

## Échecs à éviter
- Un nombre, un nom, une idée, une image ou une légende qui ne viennent pas du document.
- Un graphique dont les valeurs ne sortent pas d'un tableau du document.
- Une diapo de trop ou de moins que le plan (liste de plus de 5 puces, forme interdite).
- Un vrai nom envoyé à l'IA ; un e-mail ou téléphone sur une diapo.
- Une analyse en échec pour un seul chiffre douteux.

## Laissé au constructeur
Les consignes exactes à l'IA, les limites de caractères (mesurées avec le générateur), la manière
de repérer une colonne de nombres, la mesure de ressemblance des doublons.
