# Écran Plan Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** l'étudiant relit et modifie tout le contenu de sa soutenance après l'analyse, avec les mêmes contrôles que l'IA, puis valide.

**Architecture:** un module pur `moteur/edition.py` (description des formes, création du plan modifiable, contrôles, soutenance finale) ; un module serveur `serveur/plan.py` (lecture/écriture de `plan.json` sous verrou, versions) et ses routes dans `serveur/api.py` ; un écran React `EcranPlan.jsx` avec un éditeur générique piloté par `GET /api/formes`.

**Tech Stack:** Python 3.13, FastAPI, SQLAlchemy 2, PostgreSQL (schéma `tests`), React + Vite, Vitest.

**Spec:** `docs/superpowers/specs/2026-12-08-ecran-plan-design.md`

## Global Constraints
- Ne jamais modifier `soutenance.json` : c'est la proposition d'origine.
- Aucun chemin de fichier, aucun repère `[ÉTUDIANT-1]` dans une réponse de l'API.
- Chiffres : `moteur.nombres.absents(texte, source)` avec la source = `_pages_source` de `moteur/remplir.py` (pages de la diapo et la suivante).
- Longueurs : `LIMITES` et `BORNES` de `moteur/formes.py` ; titre de partie ≤ 70, accroche ≤ 120, phrase de conclusion ≤ 150, bilan et perspectives 0 à 4 × ≤ 80, notes ≤ 1 500.
- Écritures seulement si la commande est `plan_pret`, non expirée, plan non validé, et `version` envoyée = version actuelle ; sinon 409 avec `message`.
- Textes de l'écran en français simple, ceux de la spec.
- Commits : `git -c user.name=bigflo -c user.email=bigflo@axi-power.local commit`, message terminé par `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Jamais deux exécutions pytest sur la base en même temps.

## Review Focus
1. Une diapo d'origine **non bloquée**, renvoyée telle quelle, doit être acceptée (aucun faux refus de chiffre, de longueur ou d'image).
2. Un chiffre ajouté dans les **notes**, une **cellule** ou une **valeur** de graphique est refusé s'il n'est pas dans les pages.
3. Deux onglets : un enregistrement avec une ancienne `version` est refusé (409), sans rien perdre de l'autre.
4. `GET …/images/{nom}` avec `../` ou un nom d'une autre commande → 404.
5. La soutenance finale passe `verifier` du générateur (`generateur/construire.py`) après suppressions et réordonnancements.

---

### Task 1: `moteur/edition.py` — formes, plan modifiable, contrôles, soutenance finale

**Files:**
- Create: `moteur/edition.py`
- Test: `tests/test_edition.py` (sans base : rapide)

**Interfaces:**
- Produces:
  - `FORMES: dict[str, list[dict]]` — par forme, les champs `{cle, type, min?, max?, limite?, modifiable?}` ; `type` ∈ `texte | textes | objets | grille | graphique | image | images` ; `objets` porte `champs: [{cle, limite}]`. Pour `question`, `texte` a `modifiable: False` (il recopie une question du document).
  - `LIMITES_PLAN = {'partie_titre': 70, 'accroche': 120, 'phrase': 150, 'point_conclusion': 80, 'notes': 1500}` ; `POINTS_CONCLUSION_MAX = 4`.
  - `plan_depuis(soutenance: dict, analyse: dict) -> dict` : `{'version': 1, 'valide': False, 'parties': [{'titre', 'accroche', 'pages': [a, b], 'diapos': [diapo + 'id' + 'pages']}], 'conclusion': {...}, 'notes_fixes': {...}}` ; ids `d1, d2…` dans l'ordre ; `pages` de `analyse['plan']['parties'][k]['diapos'][j]['pages']` ; `image` réduit au nom de fichier (`Path(x).name`) pour `texte_image` et chaque élément de `galerie` ; `source` retiré (recalculé à la fin) ; `bloquee` gardé.
  - `images_permises(doc: DocumentExtrait, pages: list[int], deja: list[str]) -> list[dict]` : `[{nom, page, legende}]` des blocs `image` dont la page est dans `[pages[0], pages[1]]`, légende = bloc `legende` avec `lie_a` = id ; plus les noms de `deja` hors plage.
  - `erreurs_diapo(diapo: dict, origine: dict, doc: DocumentExtrait, permises: list[str]) -> dict[str, str]` : `{}` si bonne ; sinon `{chemin_du_champ: message}` (ex. `'puces.1.texte'`, `'notes'`, `'chiffres'`). Règles : même `type` et même `id` que `origine` ; champs de `FORMES` présents, aucun en trop (les clés `id, type, pages, bloquee, legende, notes` sont tolérées) ; textes non vides sauf `sous_texte` ; bornes ; longueurs ; tableau : même nombre de colonnes sur chaque ligne, en-tête = en-tête d'origine, rangées ≥ 2 (en-tête + 1), colonnes ≥ 2, au plus celles d'origine ; graphique : `categories` et `valeurs` de même longueur ≥ 2, valeurs numériques, au plus celles d'origine ; images ∈ `permises` ; `question.texte` == origine ; chiffres absents des pages → `{'chiffres': "Vérifie ce chiffre : 45 %. Il n'est pas écrit dans tes pages p. 3."}`. Les valeurs de graphique sont contrôlées comme textes (`str(v)`) ; un nombre de 1 à 10 reste libre.
  - `erreurs_partie(partie: dict) -> dict`, `erreurs_conclusion(conclusion: dict, doc) -> dict`, `erreurs_notes_fixes(notes: dict, doc) -> dict` (chiffres contre tout le document).
  - `alertes_plan(plan: dict, analyse: dict) -> list[dict]` : `{'type', 'diapo': id | None, 'message'}` — `chiffre_inconnu` pour chaque diapo `bloquee`, doublons (réutiliser `moteur.soutenance.doublons` sur les listes de diapos, retraduire `{partie, rang}` en id), puis `manquante` et `ecart` comme `moteur.soutenance.alertes`.
  - `soutenance_finale(soutenance: dict, plan: dict, dossier_images: Path) -> dict` : copie de `soutenance` dont `parties`, `conclusion`, `notes_fixes` viennent du plan ; images recomposées `str(dossier_images / nom)` ; `source` = `moteur.remplir.source(pages)` ; clés `id, pages, bloquee` retirées.

- [ ] **Step 1: Write the failing tests** (`tests/test_edition.py`, document fictif construit dans le test : 4 pages, un tableau 3×3 de nombres page 2, une image `img1.png` page 3 avec légende, texte page 1 contenant « 40 % »)

```python
def test_plan_depuis_ids_pages_et_noms_d_images(): ...  # ids d1.., pages reprises, image = 'img1.png', pas de 'source'
def test_diapo_d_origine_acceptee_telle_quelle(): ...   # pour chaque forme du document fictif : erreurs_diapo(d, d, doc, ['img1.png']) == {}
def test_chiffre_ajoute_dans_les_notes_refuse(): ...    # notes « 45 % » → 'chiffres' dans les erreurs, message contient '45 %'
def test_chiffre_de_la_page_suivante_accepte(): ...     # pages [1], « 12 kg » écrit page 2 → accepté
def test_texte_trop_long_et_bornes(): ...               # puce texte 81 caractères → 'puces.0.texte' ; 6 puces → 'puces'
def test_tableau_retirer_rangee_ok_ajouter_refuse(): ...
def test_graphique_valeur_inventee_refusee(): ...
def test_image_hors_partie_refusee(): ...
def test_question_texte_non_modifiable(): ...
def test_soutenance_finale_passe_le_generateur(tmp_path): ...  # après suppression + réordonnancement : verifier() de generateur/construire.py sans erreur, pas de 'id'/'pages'/'bloquee', 'source' == 'p. 2'
def test_alertes_par_id(): ...
```

- [ ] **Step 2: Run** `.venv/Scripts/python -m pytest -q tests/test_edition.py` — Expected: FAIL (`ModuleNotFoundError: moteur.edition`).
- [ ] **Step 3: Implement `moteur/edition.py`** with the interfaces above.
- [ ] **Step 4: Run** the same command — Expected: all PASS.
- [ ] **Step 5: Commit** `Écran Plan : édition des diapos et contrôles (moteur)`.

### Task 2: serveur — `serveur/plan.py` et routes

**Files:**
- Create: `serveur/plan.py`
- Modify: `serveur/api.py` (routes), `README.md` (section écran Plan)
- Test: `tests/test_plan_api.py`

**Interfaces:**
- Consumes: Task 1 (tout `moteur/edition.py`) ; `serveur.suivi_analyse.commande_active` ; `moteur.analyse._ecrire` pour écrire `plan.json` (rôle `plan`) de façon atomique.
- Produces (routes, réponses JSON) :
  - `GET /api/formes` → `{'formes': FORMES, 'limites': {...LIMITES, ...LIMITES_PLAN}}`.
  - `GET /api/commandes/{code}/plan` → `{'version', 'valide', 'parties': [{titre, accroche, diapos, images: [{nom, page, legende}]}], 'conclusion', 'notes_fixes', 'fixes': {'couverture': titre, 'sommaire': True, 'merci': True}, 'alertes', 'nb_diapos'}` ; diapos avec `id, type, pages, source` (« p. 3 ») et leurs champs ; images par nom. Crée `plan.json` s'il manque. 404 introuvable ; 409 `PAS_PRET` si pas `plan_pret`.
  - `PUT …/plan/diapos/{id}` `{version, diapo}` ; `DELETE …/plan/diapos/{id}?version=N` ; `PUT …/plan/ordre` `{version, parties: [[id…]…]}` ; `PUT …/plan/parties/{k}` `{version, titre, accroche}` ; `PUT …/plan/conclusion` `{version, conclusion}` ; `PUT …/plan/notes-fixes` `{version, notes_fixes}` ; `POST …/plan/revenir` `{version}` ; `POST …/plan/valider` `{version}` ; `POST …/plan/rouvrir`.
  - Écritures : 200 → le plan à jour (comme GET) ; 422 → `{'erreurs': {chemin: message}}` ; 409 → `{'message'}`. Messages 409 : version (« Ton plan a changé ailleurs. Recharge la page. »), dernière diapo (« Une partie garde au moins une diapo. »), bloquée (« Corrige ou supprime les diapos en rouge avant de valider. »), validé (« Ton plan est validé. Rouvre-le pour le modifier. »).
  - `GET /api/commandes/{code}/images/{nom}` → `FileResponse` ; nom refusé s'il contient `/`, `\` ou `..` ou n'est pas dans le dossier `images` de la commande → 404.
- Verrou : chaque écriture prend `select(Commande).with_for_update()` sur la commande avant de lire `plan.json`.

- [ ] **Step 1: Write the failing tests** (fixture : une commande `plan_pret` avec `extrait.json`, `analyse.json` et `soutenance.json` fictifs écrits dans `tmp_path`, comme `faire` dans `tests/test_analyse_api.py`)

```python
def test_lire_cree_le_plan_sans_chemin(): ...          # 200, ids, 'source', aucun ':\\' ni '/donnees' dans le JSON, soutenance.json inchangé
def test_pas_pret_409_et_introuvable_404(): ...
def test_enregistrer_diapo_et_version(): ...            # version 1 → 2 ; ancienne version → 409
def test_enregistrer_chiffre_invente_422(): ...
def test_supprimer_et_derniere_diapo(): ...
def test_ordre_meme_ensemble_seulement(): ...           # id manquant ou d'une autre partie → 422
def test_bloquee_empeche_valider_puis_correction(): ... # valider 409 ; corriger la diapo ; valider 200 ; écrire → 409 ; rouvrir ; écrire 200
def test_revenir_a_la_proposition(): ...
def test_images_permises_et_protegees(): ...            # image servie ; '..%2Fextrait.json' et nom inconnu → 404
def test_formes(): ...
```

- [ ] **Step 2: Run** `.venv/Scripts/python -m pytest -q tests/test_plan_api.py` — Expected: FAIL (404 sur les routes).
- [ ] **Step 3: Implement** `serveur/plan.py` and the routes in `serveur/api.py`.
- [ ] **Step 4: Run** the same command — Expected: all PASS.
- [ ] **Step 5: Commit** `Écran Plan : routes du plan modifiable`.

### Task 3: site — écran Plan

**Files:**
- Create: `site/src/creer/EcranPlan.jsx`, `site/src/creer/EditeurDiapo.jsx`, `site/src/creer/EcranPlan.test.jsx`
- Modify: `site/src/creer/api.js`, `site/src/creer/Creer.jsx` (route `plan` → `EcranPlan`, route `apercu` → `EnConstruction titre="Ton aperçu"`, pas 5 allumé pour `apercu`), `site/src/creer/creer.css`

**Interfaces:**
- Consumes: routes de la Task 2.
- Produces (`api.js`) : `lireFormes()`, `lirePlan(code)`, `enregistrerDiapo(code, id, version, diapo)`, `supprimerDiapo(code, id, version)`, `ordonnerPlan(code, version, parties)`, `enregistrerPartie(code, k, version, champs)`, `enregistrerConclusion(code, version, conclusion)`, `enregistrerNotesFixes(code, version, notes)`, `revenirPlan(code, version)`, `validerPlan(code, version)`, `rouvrirPlan(code)`. 422 → `ErreursChamps(erreurs)` ; 409 → `CommandeFermee(message)` ; 404 → `CommandeIntrouvable`.

- [ ] **Step 1: Write the failing tests** (`EcranPlan.test.jsx`, `fetch` simulé comme `EcranAnalyse.test.jsx`)

```js
test('liste par partie avec page source et étiquettes')        // 'Vérifie ton plan', titre de diapo, 'p. 3', '2 diapos à vérifier'
test('éditer une puce et enregistrer envoie la diapo et la version')
test('erreur du serveur affichée sous le champ')                 // 422 {'puces.0.texte': 'Trop long'} → texte visible
test('compteur de caractères')                                   // '12 / 80'
test('supprimer demande confirmation')
test('monter une diapo appelle ordre')
test('valider désactivé tant qu une diapo est bloquée')
test('changements non enregistrés : avertissement en changeant de diapo')
test('plan validé : bouton Modifier mon plan')
```

- [ ] **Step 2: Run** `npm --prefix site test -- --run EcranPlan` — Expected: FAIL (module introuvable).
- [ ] **Step 3: Implement** l'écran (maquette `e-plan` : liste à gauche, éditeur collant à droite, une colonne sous 1060 px ; glisser natif HTML + boutons Monter/Descendre ; vignettes d'images via `/api/commandes/{code}/images/{nom}` ; focus visible ; `prefers-reduced-motion`).
- [ ] **Step 4: Run** `npm --prefix site test -- --run` — Expected: all PASS (les 49 existants + les nouveaux).
- [ ] **Step 5: Commit** `Écran Plan : écran du site`.

### Task 4: vérification bout à bout

- [ ] **Step 1:** redémarrer le travailleur et l'API ; mettre une commande réelle de test en `plan_pret` avec une soutenance simulée (IA simulée, aucune donnée d'étudiant) et ouvrir `/creer/plan` dans le navigateur : modifier une puce, provoquer un refus de chiffre, supprimer, réordonner, valider. Expected : chaque action visible et juste.
- [ ] **Step 2:** suite complète en arrière-plan, seule : `timeout 1500 .venv/Scripts/python -m pytest -q` — Expected : tout passe.
- [ ] **Step 3: Commit** README si modifié.
