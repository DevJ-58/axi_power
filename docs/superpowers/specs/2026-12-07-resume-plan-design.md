# Moteur d'analyse, morceau 2 : résumé et plan (conception)

Décidé avec Bigflo le 7 décembre 2026 : **deux trames** selon le nombre de diapos (complète de 25 à
30, courte en dessous) ; **résumé partie par partie, puis plan** (approche 1) ; lancement à la
validation de l'écran 3 ; résultat rangé dans un fichier de la commande, noms retirés.

## Pourquoi
Après l'extraction (déjà faite) et le socle IA (morceau 1), il faut transformer le document en un
plan de soutenance : quelles parties, combien de diapos chacune, quel titre pour chaque diapo et de
quelle page elle vient. Le morceau 3 remplira ensuite chaque diapo ; le morceau 4 montrera la
progression à l'étudiant. Règles qui guident tout : **ne jamais inventer**, **chaque diapo garde sa
page source**, **le nombre de diapos choisi par l'étudiant est respecté** (ou l'écart est dit).

## Approches
- **1, retenue : partie par partie, puis le plan.** Un appel IA par partie du document (résumé qui
  cite ses pages), puis le code répartit les diapos, puis un dernier appel donne les titres.
  Pages fiables, nombre de diapos fixé par le code, un échec ne fait refaire qu'une partie.
  Environ 6 à 8 appels par commande (≈ 500 commandes par mois avec le quota gratuit).
- 2, écartée : tout le document en un appel. 1 seul appel, mais un long mémoire risque la limite
  gratuite de texte par minute, les pages citées sont moins sûres, et un échec refait tout.

## Ce qui est construit

### 1. Lancement
- `PUT /api/commandes/{code}/style` réussi : la commande passe `en_analyse` et une tâche `analyser`
  est ajoutée, **sauf** si une tâche `analyser` de cette commande attend ou tourne déjà.
- La tâche ne fait rien vers l'IA si : la commande a un `refus`, ou `consentement_ia_le` est vide
  (journal `analyse_sans_accord`, la tâche se termine sans échec).
- Si l'extraction n'est pas encore finie (pas de fichier `extrait`), la tâche est **reportée d'une
  minute sans compter d'essai**, comme pour le quota.
- `type_document`, `langue` et `nb_diapos` sont garantis par les écrans 2 et 3 ; s'il en manque un
  quand même, l'analyse échoue avec un message clair (pas d'appel IA).
- **Une étape par passage** *(choix du constructeur)* : chaque exécution de la tâche fait **un seul
  appel IA** (le prochain morceau à résumer, ou le plan), range son résultat dans
  `analyse.partiel.json`, puis se remet aussitôt dans la file avec ses essais remis à zéro. Un quota
  atteint ou une panne ne fait donc refaire que l'appel en cours, et un passage dure toujours bien
  moins que les 15 minutes après lesquelles une tâche est crue abandonnée.
- **Échec définitif** (`ReponseInvalide`, ou panne après 3 essais du même appel) *(choix du
  constructeur)* : la commande passe `echec` avec `refus = 'analyse'` ; le journal note l'étape.
  Le morceau 4 affichera le message ; aucun paiement n'a eu lieu.
- **L'étudiant revalide l'écran 3** *(choix du constructeur)* : les résumés déjà faits sont gardés
  (ils ne dépendent pas du style) ; seul le plan est refait avec le nouveau nombre de diapos. Une
  tâche qui attend ou tourne n'est pas doublée : elle relit `nb_diapos` au moment de faire le plan.

### 2. Les parties
- `structurer(doc, type_document)` (existe déjà) donne les parties, leurs pages, leur nombre de mots
  et les parties attendues mais manquantes.
- Ne gardent pas de place dans le plan : les parties `hors_presentation` (sommaire, annexes,
  bibliographie…), le bloc avant le premier titre, et les parties vides (0 mot).
- La partie de rôle `conclusion` ne devient pas une partie du plan : elle est résumée comme les
  autres, et ses idées nourrissent la conclusion. Sans partie `conclusion`, pas de diapos de
  conclusion : leurs places vont aux diapos de contenu, et « Conclusion » figure dans `manquantes`.
- Les parties manquantes sont recopiées telles quelles dans le résultat (`manquantes`) : **jamais
  remplies**.
- Document sans aucune partie exploitable : la tâche se termine, résultat `trop_pauvre`, aucun
  appel IA.

### 3. Résumé de chaque partie (IA)
- Texte de la partie = ses blocs (titres, paragraphes, légendes, lignes de tableau), chacun précédé
  de sa page (`[p. 12]`).
- **Anonymisation une seule fois** *(choix du constructeur)* : tous les blocs et les textes de pages
  sont anonymisés ensemble au début (une seule `table`, donc un repère veut dire la même chose
  partout) ; les morceaux envoyés à l'IA sont découpés dans ce texte déjà anonymisé, et les contrôles
  de chiffres se font sur les pages anonymisées.
- Partie de plus de **6 000 mots** : coupée en morceaux de 6 000 mots au plus, à la limite d'un
  bloc ; un appel par morceau, résultats mis bout à bout.
- Réponse demandée (schéma JSON) :
  `{"idees": [{"texte": str, "pages": [int]}], "chiffres": [{"valeur": str, "sens": str, "page": int}]}`
  - `idees` : les idées principales, dans la langue du document, chacune avec ses pages ;
  - `chiffres` : les nombres importants **tels qu'écrits** dans le texte, avec leur page.
- Contrôles du code après chaque réponse (sinon la réponse est redemandée, dans les 3 essais) :
  chaque page citée est dans les pages de la partie ; chaque `valeur` apparaît dans le texte de sa
  page (comparaison sans espaces). Pour cela `demander` reçoit un paramètre facultatif
  `verifier(valeur) -> str | None` (message d'erreur ou rien).

### 4. Répartition des diapos (code, sans IA)
Diapos fixes posées par le générateur :
- **trame complète** (`nb_diapos` ≥ 25) : 2 d'ouverture, couverture, sommaire, 1 intercalaire par
  partie, conclusion (2 diapos : phrase et bilan), remerciement ;
- **trame courte** (< 25) : couverture, sommaire, conclusion (1 diapo), remerciement ; ni ouverture
  ni intercalaires.
Diapos de contenu = `nb_diapos` − fixes, réparties entre les parties **au prorata des mots**, au
moins 1 par partie ; plafond par partie = `max(1, mots // 120)` (on ne délaye pas un texte court).
Si le plafond empêche d'atteindre le nombre choisi : plan plus court et champ
`ecart = {"demande": n, "possible": m}` (« ton document permet m diapos »). Si les parties sont plus
nombreuses que les diapos de contenu disponibles, les plus courtes sont fusionnées avec leur
voisine précédente ; les intercalaires suivent les parties après fusion.
Le générateur ne sait pas encore faire la trame courte : c'est au morceau 3.

### 5. Le plan (IA, un appel)
- Entrée : la liste des parties avec leurs idées (anonymisées), le nombre de diapos voulu pour
  chacune, la langue de la commande (`fr` ou `en`), le type de document.
- Réponse (schéma) :
  `{"parties": [{"titre": str, "accroche": str, "diapos": [{"titre": str, "pages": [int]}]}],
   "conclusion": {"phrase": str, "bilan": [str], "perspectives": [str]}}`
- Règles données à l'IA : titres qui affirment ou racontent (pas des étiquettes), une idée par
  diapo, rien qui ne soit dans les idées reçues, dans la langue choisie.
- Contrôles du code (sinon redemandé) : autant de parties et, dans chaque partie, exactement le
  nombre de diapos demandé ; pages dans les pages de la partie ; conclusion construite seulement à
  partir de la partie `conclusion` si elle existe (sinon `conclusion` vide, signalée manquante).

### 6. Le résultat
Fichier `analyse.json` dans le dossier de la commande (ligne `Fichier`, rôle `analyse`, effacé au
bout de 7 jours comme les autres) :
`{"version": 1, "trame": "complete"|"courte", "langue", "manquantes", "ecart", "parties":
[{"titre_document", "pages", "idees", "chiffres"}], "plan": {...}, "table": {...}}`
- Textes stockés **anonymisés** ; `table` (repères → textes exacts) sert au morceau 3 pour remettre
  les noms au moment de construire les diapos.
- La commande reste `en_analyse` (le morceau 3 la mènera à `plan_pret`).
- Chaque appel IA est noté au journal (déjà fait par `demander`), avec la partie concernée.

## Non-objectifs
Remplir les diapos, notes et questions du jury, contrôle des chiffres sur les diapos, générer le
.pptx, la trame courte dans le générateur (morceau 3) ; l'écran « On lit ton document » (morceau 4) ;
l'écran Plan.

## Échecs à éviter
- Une idée, un titre ou un chiffre qui n'est pas dans le document.
- Une diapo sans page source, ou avec une page hors de sa partie.
- Un nom, e-mail ou téléphone envoyé à l'IA, ou écrit au journal.
- Deux analyses de la même commande qui tournent en même temps.
- Une analyse en échec parce que l'extraction n'était pas finie ou que le quota est atteint.

## Laissé au constructeur
Les consignes exactes envoyées à l'IA (en suivant les règles ci-dessus), les noms internes, la
manière de fusionner deux parties trop courtes.
