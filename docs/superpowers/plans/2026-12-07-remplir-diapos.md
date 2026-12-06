# Remplir les diapos (moteur, morceau 3a) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Après le plan (morceau 2), le travailleur remplit les diapos de chaque partie (un appel IA par partie), écrit les notes des diapos fixes (un appel), contrôle tout, assemble `soutenance.json` au format du générateur et passe la commande `plan_pret`.

**Architecture:** Modules purs dans `moteur/` : `nombres.py` (repérer et comparer les nombres), `formes.py` (formes permises, limites, conversion des réponses en diapos du générateur), `notes.py` (budget de mots par diapo), `remplir.py` (appel d'une partie : entrée, schéma, contrôle), `fixes.py` (notes des diapos fixes), `soutenance.py` (doublons, alertes, assemblage). `moteur/analyse.py` les enchaîne, une étape par passage.

**Tech Stack:** Python 3.13, pytest, PostgreSQL (schéma `tests`), `moteur/ia.py` (IA simulée), `generateur/` (pour mesurer les limites).

**Spec:** `docs/superpowers/specs/2026-12-07-remplir-diapos-design.md` (suit `2026-12-07-resume-plan-design.md`).

## Global Constraints

- Ne jamais inventer : nombres, images, légendes, cellules de tableau et valeurs de graphique viennent du document ; le code recopie tableaux, valeurs de graphique et légendes.
- Formes permises décidées par le code ; `video` jamais ; `points_cles` 2 à 5 puces (jamais plus de 5).
- Les repères ne sont remplacés par les vrais noms qu'à l'assemblage ; les longueurs se mesurent après ce remplacement.
- Aucun `[E-MAIL]` ni `[TÉLÉPHONE]` sur une diapo ou dans une note.
- Chiffres : redemandé aux essais 1 et 2 ; au 3e accepté, diapo `bloquee`. Une analyse n'échoue jamais pour un chiffre.
- Notes : 130 mots par minute ; poids contenu 1, conclusion 1 chacune, couverture 0,5, sommaire 0,5, intercalaire 0,25, ouverture et merci 0 ; notes acceptées entre 50 % et 150 % du budget.
- Textes de test fictifs ; aucune clé dans le dépôt ; messages en français simple ; commit après chaque tâche (`git -c user.name=bigflo -c user.email=bigflo@axi-power.local commit`, fin `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`).

## Review Focus

- Une liste de 6 puces ou un texte trop long que le générateur couperait en deux diapos (le nombre de diapos changerait).
- Un graphique demandé sur une colonne qui contient du texte ou une cellule vide ; un anneau avec une valeur négative.
- Un nombre écrit autrement dans la diapo et dans le document (« 1 250 » / « 1250 », « 12,5 % » / « 12,5% »).
- Un nom long remis à l'assemblage qui dépasse la limite d'un titre.
- Le plan modifié après coup (empreinte) : une partie déjà remplie n'est pas assemblée avec le nouveau plan.

---

### Task 1: Les nombres

**Files:** Create `moteur/nombres.py` ; Test `tests/test_moteur_nombres.py`

**Interfaces:**
- Produces: `nombres(texte: str) -> list[str]` (nombres normalisés : espaces retirés, virgule lue comme point, `%` collé gardé à part : renvoie la partie chiffrée) ; `controles(texte) -> list[str]` (comme `nombres` mais sans les entiers 1 à 10 non suivis de `%`, sans ce qui est dans un repère `[…]`) ; `absents(texte: str, source: str) -> list[str]` (nombres contrôlés de `texte` absents de `nombres(source)`, dans leur forme écrite).

- [ ] **Step 1: Write the failing tests**
  - `test_normalisation` : `nombres('1 250 000 FCFA, 12,5 % et 40%')` → `['1250000', '12.5', '40']`.
  - `test_petits_entiers_exemptes` : `controles('3 étapes, 2 raisons, 7 % et 11 cas')` → `['7', '11']`.
  - `test_repere_ignore` : `controles('[ÉTUDIANT-12] a mesuré 45 litres')` → `['45']`.
  - `test_absents` : `absents('Débit de 1250 l et 12.5 %', 'débit : 1 250 litres ; 12,5 % de pertes')` → `[]` ; `absents('Total : 3 000', 'a : 1 000 ; b : 2 000')` → `['3 000']`.
  - `test_annee_controlee` : `absents('En 2019', 'En 2021')` → `['2019']`.
- [ ] **Step 2:** `pytest -q tests/test_moteur_nombres.py` → FAIL (module absent).
- [ ] **Step 3:** Implement (regex d'une suite de chiffres avec espaces, espaces insécables, points ou virgules internes entre chiffres).
- [ ] **Step 4:** même commande → PASS.
- [ ] **Step 5:** Commit « Moteur : repérer et comparer les nombres ».

### Task 2: Formes, limites et conversion en diapos

**Files:** Create `moteur/formes.py` ; Test `tests/test_moteur_formes.py`

**Interfaces:**
- Consumes: `DocumentExtrait` anonymisé, `Bloc`.
- Produces:
  - `LIMITES: dict[str, int]` (caractères) avec au moins : `titre`, `puce_titre`, `puce_texte`, `valeur`, `libelle`, `etape_titre`, `etape_texte`, `cycle_etape`, `ba_titre`, `ba_point`, `question`, `sous_texte`, `texte_image`, `serie`, `cellule`, `legende`.
  - `@dataclass Ressources: tableaux: dict[int, Bloc]; images: dict[int, Bloc]; questions: list[str]; nb_nombres: int` et `ressources(doc, blocs_ids: set[int]) -> Ressources` (blocs de la partie ; légende = bloc `legende` dont `lie_a` est l'image).
  - `colonnes_nombres(tableau: Bloc) -> list[int]` (colonnes dont toutes les cellules hors 1re rangée sont un nombre, avec au plus `%` ou une unité collée).
  - `formes_permises(r: Ressources) -> list[str]` (tableau §3 de la spec).
  - `diapo_generateur(rep: dict, r: Ressources, dossier_images: Path) -> dict` : convertit une diapo de réponse IA `{forme, titre, notes, contenu}` en diapo du générateur (`type`, `titre`, champs) ; le code recopie cellules (`rangees`, `colonnes`, 1re rangée toujours gardée), lit les valeurs du graphique (`float`), met la légende du document, chemins d'image absolus.
  - `erreurs_forme(rep: dict, r: Ressources, mesure: Callable[[str], int]) -> list[str]` : forme permise, bornes (2-5 puces, 2-4 valeurs, 3-5 étapes, 2-4 points, 2-4 images, ≤6 rangées, ≤5 colonnes), identifiants existants, colonne de valeurs numérique, `anneau` seulement si toutes les valeurs ≥ 0, `question.texte` égal (sans espaces ni casse) à une des `questions`, longueurs (`mesure(texte) > LIMITES[champ]`), aucun `[E-MAIL]`/`[TÉLÉPHONE]`.

- [ ] **Step 1: Write the failing tests**
  - `test_ressources_et_formes` : partie fictive avec un tableau numérique, une image et sa légende, une phrase « … ? » → `formes_permises` contient `tableau`, `graphique`, `texte_image`, `question`, pas `galerie` ni `video`.
  - `test_formes_minimales` : partie de texte seul sans nombre ni « ? » → `['points_cles', 'processus', 'cycle', 'avant_apres']`.
  - `test_colonnes_nombres` : `[['Mois','Débit','Note'],['Jan','12,5','bon'],['Fév','14 %','ok']]` → `[1]`.
  - `test_tableau_recopie` : rangées `[2]`, colonnes `[0, 1]` → `lignes == [['Mois','Débit'],['Fév','14 %']]`.
  - `test_graphique_valeurs_du_document` → `valeurs == [12.5, 14.0]`, `categories == ['Jan','Fév']`.
  - `test_erreurs_forme` : 6 puces, forme interdite, identifiant inconnu, titre trop long, `[TÉLÉPHONE]` dans une puce, question réécrite → un message chacun.
  - `test_limites_tiennent_dans_le_generateur` : un JSON du générateur (copie de `exemples/soutenance_exemple.json`, sans vidéo) où chaque champ est rempli à sa limite avec des mots larges (« MMMM ») se construit avec `generateur.construire.construire` sans erreur, et le nombre de diapos produit égale celui attendu (aucune liste coupée). Ajuster `LIMITES` jusqu'à ce que ce test passe.
- [ ] **Step 2:** `pytest -q tests/test_moteur_formes.py` → FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** → PASS.
- [ ] **Step 5:** Commit « Moteur : formes permises, limites et diapos du générateur ».

### Task 3: Budget des notes

**Files:** Create `moteur/notes.py` ; Test `tests/test_moteur_notes.py`

**Interfaces:**
- Consumes: `Repartition` (trame, parties, conclusion).
- Produces: `MOTS_MINUTE = 130` ; `POIDS = {'contenu': 1, 'conclusion': 1, 'couverture': .5, 'sommaire': .5, 'intercalaire': .25}` ; `budget(duree_min: int, rep: Repartition) -> int` (mots pour une diapo de poids 1) ; `mots_pour(role, budget) -> int` ; `dans_le_budget(texte, attendu) -> bool` (50 % à 150 %).

- [ ] **Step 1: Write the failing tests**
  - `test_budget_exemple_de_la_spec` : trame courte, 16 diapos de contenu, conclusion présente, 15 min → `budget == round(15 * 130 / 18) == 108`.
  - `test_budget_trame_complete` : 6 parties, 12 contenus, conclusion, 20 min → poids `12 + 2 + 0,5 + 0,5 + 6 × 0,25 = 16,5`.
  - `test_dans_le_budget` : 100 attendus → 49 mots refusés, 50 et 150 acceptés, 151 refusés.
- [ ] **Step 2-4:** FAIL puis PASS (`pytest -q tests/test_moteur_notes.py`).
- [ ] **Step 5:** Commit « Moteur : budget des notes de l'orateur ».

### Task 4: Remplir une partie (appel IA)

**Files:** Create `moteur/remplir.py` ; Test `tests/test_moteur_remplir.py`

**Interfaces:**
- Consumes: Tasks 1-3 ; plan d'une partie (`{titre, accroche, titres_document, pages, diapos:[{titre, pages}]}`) ; `table` (repères → vrais textes).
- Produces:
  - `MOTS_MAX_ENTREE = 15000` ; `texte_partie(doc, partie_plan, structure) -> str` (pages citées, blocs avec `[p. N]`, tableaux annoncés `[tableau 12]` avec leurs rangées, images `[image 7 : légende]` ; réduit selon la spec si trop long).
  - `SCHEMA_REMPLIR` : `{"diapos": [{"forme", "titre", "notes", "contenu": object}]}` (tous requis).
  - `consigne_remplir(langue, formes, mots_notes) -> str` (règles par forme, limites de `LIMITES`, ne pas calculer de nombre, garder les repères, notes rédigées à l'oral dans la langue choisie).
  - `verifier_remplir(partie_plan, r, doc, table, mots_notes) -> Callable[[dict], str | None]` : nombre et ordre des diapos ; `erreurs_forme` avec `mesure = len(reinjecter(texte, table))` ; notes dans le budget ; chiffres : `absents(texte_diapo_et_notes, pages de la diapo + page suivante)` refusés **aux appels 1 et 2 du vérificateur seulement** (compteur dans la fermeture).
  - `diapos_finales(reponse, partie_plan, r, doc, dossier_images) -> list[dict]` : `diapo_generateur` + `notes`, `source` (« p. 3 » / « p. 3-4 ») et `bloquee: {"raison": "chiffre_inconnu", "nombres": [...]}` quand des chiffres restent absents.

- [ ] **Step 1: Write the failing tests** (document fictif de 2 pages avec un tableau et une image) :
  - `test_texte_partie_annonce_tableaux_et_images`.
  - `test_texte_partie_reduit_si_trop_long` : pages de 10 000 mots → ≤ 15 000 mots.
  - `test_verifier_nombre_de_diapos` : une diapo de moins → message.
  - `test_verifier_longueur_apres_noms` : titre de 75 caractères avec `[ÉTUDIANT-1]` → refusé si le vrai nom fait dépasser `LIMITES['titre']`.
  - `test_chiffre_inconnu_redemande_puis_bloque` : `demander` avec une IA simulée qui répond 3 fois un chiffre absent → accepté au 3e ; `diapos_finales` marque `bloquee` avec ce nombre.
  - `test_chiffre_juste_accepte_page_suivante`.
  - `test_notes_hors_budget_refusees`.
- [ ] **Step 2-4:** FAIL puis PASS (`pytest -q tests/test_moteur_remplir.py`).
- [ ] **Step 5:** Commit « Moteur : remplir une partie, formes et chiffres contrôlés ».

### Task 5: Notes des diapos fixes, doublons et assemblage

**Files:** Create `moteur/fixes.py`, `moteur/soutenance.py` ; Test `tests/test_moteur_fixes.py`, `tests/test_moteur_soutenance.py`

**Interfaces:**
- Produces (`fixes.py`) : `entree_fixes(plan, resumes, langue) -> str` ; `SCHEMA_FIXES` = `{"couverture": str, "sommaire": str, "intercalaires": [str], "conclusion": str}` ; `consigne_fixes(langue, mots)` ; `verifier_fixes(plan, rep, doc, budget)` (autant d'intercalaires que de parties, budgets par rôle, chiffres contrôlés contre tout le document avec la même règle 2 essais puis tolérance ; sans partie conclusion, `conclusion` doit être vide).
- Produces (`soutenance.py`) :
  - `doublons(parties) -> list[dict]` (ressemblance `difflib.SequenceMatcher` ≥ 0,8 sur le texte normalisé des diapos) ;
  - `alertes(analyse, parties) -> list[dict]` (`chiffre_inconnu`, `doublon`, `manquante`, `ecart`, chacune `{type, diapo, message}` en français simple) ;
  - `type_soutenance(type_document, langue) -> str` (« Soutenance de mémoire », « Rapport de stage », « Exposé », « Soutenance de projet » ; en anglais : « Thesis defence », « Internship report », « Presentation », « Project defence ») ;
  - `titre_court(theme) -> str` (≤ 28 caractères, coupé au mot) ;
  - `assembler_soutenance(commande, analyse, parties_remplies, fixes, logo: str | None) -> dict` : format du générateur (`langue`, `palette` de `serveur.style.PALETTES`, `polices` `{"titres": "Syne", "texte": "Manrope"}`, `trame`, `meta`, `parties`, `conclusion` + `notes`, `notes_fixes`, `merci: {}`), puis `reinjecter(…, table)`.

- [ ] **Step 1: Write the failing tests**
  - `test_fixes_intercalaires_comptes`, `test_fixes_sans_conclusion`.
  - `test_doublons` : deux diapos quasi identiques → 1 alerte ; deux diapos différentes → 0.
  - `test_titre_court` : thème de 60 caractères → ≤ 28, finit sur un mot entier.
  - `test_assembler_soutenance` : vrais noms remis, `meta.auteur` = nom de la commande, palette `bleu` → couleurs de `PALETTES['bleu']`, `generateur.construire.charger` accepte le fichier écrit (sans `notes_fixes` gênant).
- [ ] **Step 2-4:** FAIL puis PASS.
- [ ] **Step 5:** Commit « Moteur : notes des diapos fixes, doublons et assemblage ».

### Task 6: Enchaînement dans l'analyse, README

**Files:** Modify `moteur/analyse.py` ; Modify `README.md` ; Test `tests/test_moteur_analyse.py`

**Interfaces:**
- Consumes: Tasks 1-5.
- Produces: après le plan, unités `r{k}` (une par partie du plan, avec `empreinte` = hachage de la partie du plan) puis `fixes`, dans `analyse.partiel.json` ; dernière étape : `soutenance.json` (Fichier rôle `soutenance`), `analyse.json` complété par `alertes`, commande `plan_pret`, retour `'fini'`. Un plan dont l'empreinte a changé refait l'unité.

- [ ] **Step 1: Write the failing tests** (`IAJuste` étendue : répond à `SCHEMA_REMPLIR` avec des `points_cles` justes et à `SCHEMA_FIXES`) :
  - `test_analyse_complete_jusqu_au_plan_pret` : appels = résumés + plan + parties + 1 ; `soutenance.json` existe, commande `plan_pret`, « Awa Koné » remis dans `meta.auteur` et dans un titre.
  - `test_empreinte_refait_la_partie` : modifier une partie du plan dans `analyse.json` puis relancer → seule cette unité est redemandée.
  - `test_chiffre_douteux_n_echoue_pas` : l'IA donne 3 fois un chiffre absent → `soutenance.json` existe, diapo `bloquee`, alerte `chiffre_inconnu`, commande `plan_pret`.
  - Les tests existants de `test_moteur_analyse.py` sont adaptés (nombre d'appels, fin à `plan_pret`).
- [ ] **Step 2-4:** FAIL puis PASS ; puis `pytest -q` (toute la suite) et `npm --prefix site test` → PASS.
- [ ] **Step 5:** README (section « morceau 3a ») ; commit « Moteur : diapos remplies et soutenance.json ; README ».
