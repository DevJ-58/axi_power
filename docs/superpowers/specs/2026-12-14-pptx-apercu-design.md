# Morceau 3c : fabriquer le .pptx et montrer l'aperçu

## Pourquoi

L'étudiant ne paie qu'après avoir vu ses vraies diapos (conception générale, étape 6). Aujourd'hui,
« Valider et voir l'aperçu » mène à une page « en construction » : le plan validé ne devient pas
encore un fichier. Ce morceau fabrique le .pptx à partir du plan validé et montre les diapos en
images, sans donner le fichier (il viendra après le paiement, morceau suivant).

## Objectifs

- Après « Valider », le travailleur fabrique le .pptx puis les images d'aperçu.
- Écran Aperçu : progression pendant la fabrication, puis toutes les diapos en images.
- « Générer une autre version » : **même texte, autre mise en page** (choix de Bigflo). 2 fois gratuites.
- « Modifier mon plan » depuis l'aperçu.
- Un texte trop long pour sa diapo ramène au Plan, sur la diapo concernée.
- Combler deux trous du générateur : la trame courte et les notes des diapos fixes.

## Non-objectifs

- Paiement, téléchargement du .pptx (morceau suivant). Le .pptx n'est servi par aucune route ici.
- Questions du jury (morceau 3b).
- Réécrire le texte par l'IA pour une autre version (refusé par Bigflo).
- Jouer Morph dans l'aperçu (LibreOffice ne le joue pas : limite connue, déjà écrite).

## Anti-objectifs (échec même si ça marche)

- Un texte, un chiffre ou une image qui n'est pas dans le plan validé apparaît dans le .pptx ou l'aperçu.
- Le .pptx ou une image sans filigrane est récupérable avant paiement.
- Une diapo aplatie en image dans le .pptx (règle du skill pptx-soutenance-morph).
- Un texte qui déborde : on coupe ou on renvoie au plan, jamais de débordement.

## Contraintes

- Budget : tout tourne sur le serveur, sans service payant. Aucun appel à l'IA dans ce morceau.
- Rendu : LibreOffice (.pptx → PDF), pypdfium2 (PDF → images), Pillow (filigrane). Le même chemin en
  local et en ligne : Bigflo installe LibreOffice sur son PC (décidé).
- Les polices des templates doivent être installées là où LibreOffice tourne (sinon l'aperçu ment) :
  le travailleur vérifie qu'elles sont trouvées et le dit dans le journal.
- Secrets dans `.env`, rien dans le dépôt ; aucun document d'étudiant dans le dépôt.

## Approches

1. **LibreOffice partout (choisie).** Un seul chemin, l'aperçu local est celui des étudiants.
   Coût : installation de LibreOffice en local (gratuit).
2. PowerPoint en local et LibreOffice en ligne : rendu local plus fidèle, mais deux chemins dans le
   code et un aperçu local différent de celui des étudiants. Écartée par Bigflo.
3. Dessiner les images en Python : une deuxième copie du générateur à tenir à jour. Écartée.

Pour l'autre version : **décaler les variantes de mise en page et changer la graine des objets 3D**
(choisi), plutôt que réécrire le texte (risque d'inventer, coûte de l'IA).

## Ce qui est décidé

### Parcours et statuts

- « Valider » (écran Plan) : le plan est marqué validé, une tâche `generer` est mise en file, l'écran
  Aperçu s'ouvre et montre la progression. Le statut reste `plan_pret` pendant la fabrication.
- Fabrication réussie : statut `apercu_pret`.
- « Modifier mon plan » sur l'aperçu : statut `plan_pret`, plan rouvert (comme `rouvrir`), les images
  d'aperçu et le .pptx précédents sont effacés. Revalider refabrique, **sans compter** une régénération.
- « Générer une autre version » : seulement à l'état `apercu_pret`, et si `regenerations < 2` ;
  incrémente `regenerations` et refabrique avec la version suivante. Après 2, le bouton est remplacé par
  « Tu as utilisé tes 2 autres versions. ». La version montrée est toujours la dernière.
- Écran Suivi : `apercu_pret`, et `plan_pret` avec plan validé, mènent à l'Aperçu (aujourd'hui seul
  `apercu_pret` y mène).

### Tâche `generer` (travailleur)

1. Lit `soutenance.json` et `plan.json`, appelle `soutenance_finale`, écrit `finale.json`.
2. `construire(finale.json, sortie.pptx, version=n)` : `n` = nombre de régénérations.
3. Convertit en PDF avec LibreOffice (sans interface, délai maximum 3 minutes), puis chaque page en
   JPEG de **1280 px de large**, qualité 70, avec un filigrane diagonal « APERÇU · axi_power » répété,
   semi-transparent. Le PDF est effacé après.
4. Écrit l'avancement (`etape` : construction, conversion, images ; `fait`/`total` pour les images)
   comme l'analyse le fait déjà, pour l'écran.
5. Fichiers enregistrés dans `fichiers` (rôles `pptx`, `apercu`), effacés à l'expiration de la commande.

### Générateur

- `version` : décale `variante` de chaque type (`variante = compte + version`), le choix parmi
  `VARIANTES_POINTS` part d'un autre rang, et la graine du `Metteur` (objets 3D) vaut `7 + version`.
  Version 0 = le rendu d'aujourd'hui (les tests existants ne bougent pas).
- **Trame courte** (`trame == 'courte'`, moins de 25 diapos) : pas les 2 diapos d'ouverture, pas
  d'intercalaire, conclusion en 1 diapo (la phrase, ou le bilan s'il n'y a pas de phrase). La trame
  complète ne change pas.
- **Notes des diapos fixes** : `notes_fixes.couverture`, `.sommaire` et `.intercalaires[k]` vont dans
  les notes de l'orateur de ces diapos.
- **Texte trop long** : l'erreur dit quelle diapo du plan (son `id`) et quel champ. Le travailleur
  rouvre le plan, marque cette diapo `bloquee` avec la raison `trop_long` et le message
  « Ce texte est trop long pour tenir sur la diapo : raccourcis-le. », et met la commande à `plan_pret`.
  L'écran Aperçu renvoie alors au Plan, sur cette diapo. Pour une diapo fixe (couverture, conclusion),
  même chose sur l'élément concerné (titre de partie, conclusion).

### Routes

- `GET /api/commandes/{code}/apercu` → `{etat: 'en_cours'|'pret'|'trop_long'|'echec', etapes, images:
  [{n, url}], regenerations, regenerations_max: 2}`.
- `GET /api/commandes/{code}/apercu/{n}.jpg` → l'image filigranée (nom vérifié, pas de chemin).
- `POST /api/commandes/{code}/apercu/autre-version` → 409 si pas `apercu_pret` ou plus de régénération.
- `POST /api/commandes/{code}/apercu/modifier` → rouvre le plan.

### Écran Aperçu (étape 5)

```
Ton aperçu                                     28 diapos
[barre de progression tant que ça fabrique : Construction · Conversion · Images 12/28]
┌────┐ ┌────┐ ┌────┐
│ 1  │ │ 2  │ │ 3  │   ← vignettes ; un clic ouvre la diapo en grand, flèches pour passer
└────┘ └────┘ └────┘
L'aperçu montre le contenu et la mise en page ; les transitions s'affichent dans PowerPoint.
[ Générer une autre version (2 restantes) ]   [ Modifier mon plan ]
```
- Le bouton de paiement n'existe pas encore (morceau suivant) : une phrase dit « Paiement : bientôt ».

## Laissé au constructeur

- Le découpage du code entre `serveur/` (tâche, routes) et un petit module de rendu
  (`apercu/` ou `generateur/rendu.py`), en suivant les habitudes du dépôt.
- Le dessin exact du filigrane, tant qu'il couvre toute l'image et laisse le texte lisible.
- Les tests de conversion réelle LibreOffice sont sautés si LibreOffice n'est pas installé.

## Précisions après relecture (choix de Claude, à vérifier par Bigflo)

1. **Texte trop long → quelle diapo du plan.** `soutenance_finale` garde l'`id` de chaque diapo ; le
   générateur le recopie dans chaque entrée de son plan (une diapo coupée en (1/2), (2/2) garde le même
   `id`). Une nouvelle erreur `TexteTropLongPlan(id, champ, message)` (sous-classe d'`ErreurSoutenance`,
   donc l'outil en ligne de commande ne change pas) remplace le message « diapo N ».
2. **Diapos fixes trop longues.** Titre ou accroche de partie (intercalaire) → la partie est marquée
   `bloquee` dans `plan.json`, l'écran Plan l'affiche en rouge comme une diapo. Conclusion → idem sur la
   conclusion. Couverture (thème de l'écran 2, 90 caractères au plus) : le générateur réduit la taille
   du texte ; s'il ne tient toujours pas, l'aperçu passe en `echec` avec « Ton thème est trop long pour
   la couverture : écris-nous sur WhatsApp. » Enregistrer l'élément retire son `bloquee` (comme
   aujourd'hui pour les diapos).
3. **Pendant la fabrication, le plan est fermé.** Tant qu'une tâche `generer` attend ou tourne :
   `rouvrir`, « Modifier mon plan » et « Autre version » répondent 409 « Ton aperçu est en cours de
   fabrication. ». La tâche porte la `version` du plan qu'elle fabrique ; si le plan a changé entre-temps,
   elle s'arrête sans rien écrire.
4. **Échec technique** (LibreOffice planté ou trop lent, après les essais normaux de la file) : la
   commande reste `plan_pret` avec le plan validé, l'aperçu dit « La fabrication a échoué. » avec un
   bouton « Réessayer » qui remet la tâche en file **sans compter** une régénération.
5. **Ce que change `version`** : (a) l'ordre de préférence de `VARIANTES_POINTS` tourne de `version`
   rangs ; (b) `variante = compte + version` pour les types à plusieurs variantes ; (c) graine des objets
   3D `7 + version`. Test : sur un plan d'exemple d'au moins 4 diapos `points_cles`, les versions 0, 1 et
   2 donnent chacune une suite de mises en page différente des deux autres.
6. **Avancement** : fichier `apercu_partiel.json` (nouveau rôle), réécrit à chaque étape et après chaque
   image, lu par `GET …/apercu` comme `analyse_partiel` pour l'analyse. « Pas de tâche » et « tâche en
   échec » se distinguent par l'état de la tâche.
7. **Fichiers d'une nouvelle version** : fabriqués dans un dossier neuf ; les lignes `pptx`/`apercu`
   de l'ancienne version ne sont remplacées (et ses fichiers effacés) qu'une fois la nouvelle finie.
   Pendant une autre version, l'écran montre la progression, pas d'images à moitié faites.
8. **Contrôle du générateur** (`rapport['ok']` faux) : noté dans le journal, n'empêche pas l'aperçu
   (les vérifications bloquantes sont déjà faites par le plan et par `TexteTropLong`).
9. **Routes de l'aperçu** : elles ont leur propre lecture de la commande (pas `plan.contexte()`, qui
   n'accepte que `plan_pret`). Suivi : seul `plan_pret` change ; il mène à l'Aperçu si le plan est validé.
