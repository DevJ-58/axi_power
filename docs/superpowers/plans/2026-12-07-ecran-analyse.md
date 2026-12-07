# Écran d'analyse (morceau 4) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** l'étudiant suit la progression réelle de son analyse, garde son code, et sait quoi faire en cas de document trop court, de file d'attente ou d'échec.

**Architecture:** le moteur écrit son avancement dans `analyse.partiel.json` et s'arrête avant l'IA si le document est trop court ; une route de lecture le traduit en 5 étapes ; le site l'interroge toutes les 3 s.

**Tech Stack:** Python 3, FastAPI, SQLAlchemy, pytest (schéma `tests`) ; React + Vite, Vitest.

**Spec:** `docs/superpowers/specs/2026-12-07-ecran-analyse-design.md`

## Global Constraints
- Textes en français simple, repris de la maquette `design/maquette/parcours.html` (section `e-analyse`).
- Aucun chemin de fichier ni texte du document dans les réponses de l'API.
- Aucun appel à l'IA avant le choix de l'étudiant quand le document est trop court.
- Aucun secret dans le code ; commits signés `bigflo` avec la ligne Co-Authored-By.

## Review Focus
- Un rafraîchissement pendant l'écart : « Continuer » cliqué deux fois ne crée pas deux chaînes d'analyse.
- Une commande en file depuis longtemps puis reprise : l'écran quitte l'état `file`.
- Un `analyse.partiel.json` illisible ou absent : la route répond `en_cours` (étape 2 en cours), sans planter.
- La limite des 2 analyses : une commande expirée, payée ou en échec ne compte pas ; la commande elle-même non plus.
- Un code inconnu ou expiré : 404, et le site revient à l'écran 1.

---

### Task 1: Moteur — avancement et arrêt sur écart

**Files:** Modify `moteur/analyse.py` ; Test `tests/test_moteur_analyse.py`

**Interfaces:**
- Produces: `partiel['avancement'] = {'etape': 'resume'|'plan'|'diapos', 'fait': int, 'total': int, 'parties': int}` écrit à chaque passage ; si `rep.ecart` et aucun accord (`analyse.json` sans `ecart_accepte`) et pas encore de plan : `analyse.json` = `{version, langue, manquantes, en_attente: 'ecart', ecart, ...}`, retour `'arret'`, aucun appel IA. `accepter_ecart(session, commande) -> bool` : écrit `ecart_accepte: True` dans `analyse.json`, retire `en_attente`, ajoute une tâche `analyser` s'il n'y en a pas déjà une ; `False` si la commande n'attend pas ce choix.

- [ ] **Step 1: tests** : `test_ecart_arrete_avant_l_ia` (nb_diapos=30 → aucun appel, `en_attente == 'ecart'`, `ecart.possible < 30`) ; `test_ecart_accepte_va_jusqu_au_plan_pret` (accepter puis jusqu'au bout → `plan_pret`, `accepter_ecart` une 2e fois → False, une seule tâche en attente après le 1er accord) ; `test_avancement_ecrit` (après le 1er passage : `etape == 'resume'`, `fait == 1`, `total == 4`, `parties == 3`).
- [ ] **Step 2-4:** FAIL puis PASS (`pytest -q tests/test_moteur_analyse.py`).
- [ ] **Step 5:** commit « Moteur : avancement de l'analyse et arrêt avant l'IA si le document est trop court ».

### Task 2: Serveur — route de suivi et « continuer »

**Files:** Create `serveur/suivi_analyse.py` ; Modify `serveur/api.py` ; Test `tests/test_analyse_api.py`

**Interfaces:**
- Produces: `etat_analyse(session, code) -> dict | None` (format de la spec §1 ; `etapes` toujours 5 lignes en `en_cours`) ; `GET /api/commandes/{code}/analyse` ; `POST /api/commandes/{code}/analyse/continuer` → 200 `{continue: true}`, 409 si rien à continuer, 404 inconnu.

- [ ] **Step 1: tests** : chaque état (`en_cours` sans partiel, `en_cours` avec avancement résumé 2/4, `file` avec position 2, `ecart`, `trop_pauvre`, `echec`, `pret`) ; partiel illisible → `en_cours` ; aucune clé `chemin` ni texte du document dans la réponse ; `continuer` deux fois → 200 puis 409.
- [ ] **Step 2-4:** FAIL puis PASS.
- [ ] **Step 5:** commit « Serveur : suivi de l'analyse et choix du document trop court ».

### Task 3: Limite de 2 analyses non payées par numéro

**Files:** Modify `serveur/style.py` ; Test `tests/test_style_api.py`

**Interfaces:**
- Produces: `ANALYSES_NON_PAYEES_MAX = 2` ; `enregistrer_style` lève `CommandeFermee(MESSAGE_LIMITE)` (409) si 2 autres commandes non expirées du même `whatsapp` sont en `en_analyse`, `plan_pret`, `apercu_pret` ou `paiement_attente`.

- [ ] **Step 1: tests** : 2 autres analyses → 409 et message ; une expirée, une payée ou en échec ne compte pas.
- [ ] **Step 2-4:** FAIL puis PASS.
- [ ] **Step 5:** commit « Style : au plus 2 analyses non payées par numéro ».

### Task 4: Site — écran d'analyse

**Files:** Create `site/src/creer/EcranAnalyse.jsx`, `site/src/creer/EcranAnalyse.test.jsx` ; Modify `site/src/creer/api.js`, `site/src/creer/Creer.jsx`, `site/src/creer/creer.css`

**Interfaces:**
- Consumes: Task 2.
- Produces: `lireAnalyse(code)`, `continuerAnalyse(code)` dans `api.js` ; route `analyse` → `EcranAnalyse`, route `plan` → « en construction » (étape 4 allumée).

- [ ] **Step 1: tests** (fetch simulé) : étapes affichées et code visible ; « Voir mon plan » désactivé puis actif à `pret` ; état `file` (position) ; `ecart` → bouton « Continuer avec 14 diapos » appelle `continuer` ; `trop_pauvre` et `echec` montrent leur message ; 404 → retour à `/creer`.
- [ ] **Step 2-4:** FAIL puis PASS (`npm --prefix site test`).
- [ ] **Step 5:** commit « Site : écran d'analyse ».

### Task 5: README et vérification

- [ ] README : section « L'écran d'analyse (morceau 4) ».
- [ ] `pytest -q` (seul, en arrière-plan) et `npm --prefix site test` → PASS ; essai réel dans le navigateur avec l'IA simulée si possible.
- [ ] commit « README : écran d'analyse ».
