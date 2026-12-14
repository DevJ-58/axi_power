# Morceau 3c : .pptx et aperçu — plan de travail

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Après « Valider », fabriquer le .pptx du plan validé, le montrer en images filigranées sur un
écran Aperçu, avec « Générer une autre version » (mise en page seulement, 2 fois) et « Modifier mon plan ».

**Architecture:** Le générateur reçoit une `version` et gère la trame courte, les notes fixes et une erreur
« trop long » qui nomme l'élément du plan. Un module de rendu transforme le .pptx en JPEG filigranés
(LibreOffice → PDF → pypdfium2 → Pillow). Une tâche `generer` du travailleur enchaîne tout et écrit
l'avancement ; de nouvelles routes et l'écran Aperçu le lisent.

**Tech Stack:** Python 3.13, python-pptx, pypdfium2, Pillow, LibreOffice (soffice), FastAPI, SQLAlchemy 2,
PostgreSQL (schéma `tests`), React + Vite + Vitest.

**Spec:** `docs/superpowers/specs/2026-12-14-pptx-apercu-design.md`

## Global Constraints

- Aucun texte, chiffre ou image hors du plan validé dans le .pptx ou l'aperçu ; aucune diapo aplatie en image dans le .pptx.
- Le .pptx n'est servi par aucune route ; seules les images filigranées le sont.
- Images : JPEG 1280 px de large, qualité 70, filigrane diagonal répété « APERÇU · axi_power », semi-transparent.
- LibreOffice sans interface, délai maximum 3 minutes ; le PDF intermédiaire est effacé.
- `regenerations` max 2 ; modifier puis revalider, et « Réessayer » après échec, ne comptent pas.
- Messages exacts : « Ton aperçu est en cours de fabrication. » ; « Ce texte est trop long pour tenir sur la diapo : raccourcis-le. » ; « La fabrication a échoué. » ; « Ton thème est trop long pour la couverture : écris-nous sur WhatsApp. » ; « Tu as utilisé tes 2 autres versions. » ; « L'aperçu montre le contenu et la mise en page ; les transitions s'affichent dans PowerPoint. »
- Version 0 = rendu actuel : les tests existants du générateur restent verts sans changement.
- Ne jamais lancer deux suites pytest sur la base en même temps ; la suite complète tourne en arrière-plan.
- Commits : `git -c user.name=bigflo -c user.email=bigflo@axi-power.local commit`, message terminé par `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. Double clic sur « Autre version » ou « Valider » : une seule tâche `generer` en file (test tâche 4).
2. Plan rouvert pendant qu'une vieille tâche tourne : la tâche voit une autre version du plan et n'écrit rien (test tâche 4).
3. Nom d'image d'aperçu fabriqué (`../`, `0.jpg`, `99.jpg`, `1.png`) : 404, jamais un fichier hors du dossier (test tâche 5).
4. Commande expirée ou code inconnu sur toutes les routes d'aperçu : 404 avec le message habituel (test tâche 5).
5. Rafraîchir l'écran Aperçu pendant la fabrication : la progression reprend, pas de nouvelle tâche (test tâche 6).

---

### Task 1: Générateur — version, trame courte, notes fixes

**Files:**
- Modify: `generateur/construire.py`
- Test: `tests/test_generateur.py`

**Interfaces:**
- Produces: `planifier(data, a_couper=frozenset(), version=0) -> list[dict]` ; `construire(chemin_json, sortie, version=0) -> dict` (le `rapport` d'aujourd'hui).

- [ ] **Step 1: Write the failing tests** (sur la fixture `exemple` existante, complétée si besoin pour avoir au moins 4 diapos `points_cles`)

```python
def test_versions_donnent_des_mises_en_page_differentes(exemple):
    data = charger(exemple)
    suites = [tuple(e.get('mise', e['typ']) for e in planifier(data, version=v)) for v in (0, 1, 2)]
    assert len(set(suites)) == 3

def test_version_0_inchangee(exemple):
    data = charger(exemple)
    assert planifier(data) == planifier(data, version=0)

def test_trame_courte_sans_ouverture_ni_intercalaire(exemple):
    data = charger(exemple); data['trame'] = 'courte'
    typs = [e['typ'] for e in planifier(data)]
    assert 'graine' not in typs and 'deploiement' not in typs and 'intercalaire' not in typs
    assert typs[:2] == ['couverture', 'sommaire'] and typs[-1] == 'merci'
    assert typs.count('conclusion') + typs.count('bilan') <= 1

def test_notes_fixes_dans_les_notes(exemple, tmp_path):
    # notes_fixes = {'couverture': 'Note couverture', 'sommaire': 'Note sommaire', 'intercalaires': ['Note partie 1', ...]}
    # construire puis relire le .pptx : la diapo couverture a « Note couverture » dans ses notes,
    # le sommaire « Note sommaire », le 1er intercalaire « Note partie 1 ».
```

- [ ] **Step 2: Run** `.venv/Scripts/python -m pytest tests/test_generateur.py -q -p no:cacheprovider` — Expected: les 4 nouveaux tests FAIL (paramètre `version` inconnu, trame ignorée, notes absentes).

- [ ] **Step 3: Implement.** `version` : la liste `VARIANTES_POINTS` utilisée pour le départage tourne de `version` rangs (`L[v % n:] + L[:v % n]`) ; `variante = compte + version` ; `Metteur(..., graine=7 + version)`. Trame courte (`data.get('trame') == 'courte'`) : pas d'ouverture, pas d'intercalaire, une seule diapo de conclusion (`conclusion_phrase` si `phrase`, sinon `conclusion_bilan`). Notes fixes : lues dans `data['notes_fixes']` et mises dans les notes de la couverture, du sommaire et de l'intercalaire `k`, avant la ligne « source ». `charger` accepte `trame` et `notes_fixes` sans les exiger.

- [ ] **Step 4: Run** la même commande — Expected: PASS, anciens tests compris.

- [ ] **Step 5: Commit** `git add generateur/construire.py tests/test_generateur.py` — « Générateur : version de mise en page, trame courte, notes des diapos fixes ».

### Task 2: Texte trop long rattaché au plan

**Files:**
- Modify: `generateur/construire.py`, `generateur/texte.py`, `moteur/edition.py`
- Test: `tests/test_generateur.py`, `tests/test_edition.py`

**Interfaces:**
- Consumes: Task 1.
- Produces: `class TexteTropLongPlan(ErreurSoutenance)` avec attributs `ident: str`, `message: str` ; `ident` vaut l'`id` de la diapo (`d3`…), `partie:<k>` (intercalaire), `conclusion`, ou `couverture`. `soutenance_finale` garde la clé `id` de chaque diapo.

- [ ] **Step 1: Write the failing tests**

```python
def test_diapo_trop_longue_nomme_son_id(exemple, tmp_path):
    # une diapo tableau (non coupable) avec id 'd7' et une cellule de 400 caractères
    with pytest.raises(TexteTropLongPlan) as e:
        construire(chemin, tmp_path / 'x.pptx')
    assert e.value.ident == 'd7'

def test_points_cles_coupes_gardent_leur_id(exemple):
    # une diapo points_cles id 'd2' à 6 puces : les deux morceaux de planifier portent ident 'd2'

def test_titre_de_partie_trop_long(exemple, tmp_path):   # ident == 'partie:0'
def test_couverture_trop_longue(exemple, tmp_path):       # ident == 'couverture', après un essai en plus petit

def test_soutenance_finale_garde_les_id():                 # dans tests/test_edition.py
    assert [d['id'] for d in finale['parties'][0]['diapos']] == ['d1', 'd2']
```

- [ ] **Step 2: Run** `pytest tests/test_generateur.py tests/test_edition.py -q` — Expected: FAIL (`TexteTropLongPlan` inconnu, `id` retiré).

- [ ] **Step 3: Implement.** `planifier` recopie `ident` dans chaque entrée (diapo : son `id` ; intercalaire : `partie:k` ; conclusion : `conclusion` ; couverture : `couverture`). Dans `construire`, une `TexteTropLong` non résolue par la coupe devient `TexteTropLongPlan(ident, message)`. Couverture : un second essai avec le titre réduit (taille ×0,8) avant l'erreur. `charger` ignore `id`.

- [ ] **Step 4: Run** — Expected: PASS.

- [ ] **Step 5: Commit** — « Générateur : un texte trop long nomme l'élément du plan ».

### Task 3: Rendu en images filigranées

**Files:**
- Create: `generateur/rendu.py`
- Test: `tests/test_rendu.py`

**Interfaces:**
- Produces: `filigraner(image: PIL.Image.Image) -> PIL.Image.Image` ; `pptx_en_images(pptx: Path, dossier: Path, avancer: Callable[[int, int], None] | None = None) -> list[Path]` (fichiers `1.jpg`…`N.jpg`, appelle `avancer(fait, total)` après chaque image) ; `class RenduImpossible(RuntimeError)`. Réutilise `extraction.conversion._soffice()` pour trouver LibreOffice.

- [ ] **Step 1: Write the failing tests**

```python
def test_filigrane_change_l_image_partout():
    blanc = Image.new('RGB', (1280, 720), 'white')
    f = filigraner(blanc)
    # chaque quart de l'image contient des pixels non blancs
def test_filigrane_laisse_lire():
    # sur fond blanc, aucun pixel plus sombre que 150 (semi-transparent)
@pytest.mark.skipif(_soffice() is None, reason='LibreOffice absent')
def test_pptx_en_images(exemple, tmp_path):
    # construire l'exemple, puis pptx_en_images : autant de JPEG que de diapos, 1280 px de large,
    # aucun .pdf restant, avancer appelé avec (N, N) en dernier
def test_sans_libreoffice(monkeypatch, tmp_path):
    # _soffice renvoie None -> RenduImpossible
```

- [ ] **Step 2: Run** `pytest tests/test_rendu.py -q` — Expected: FAIL (module absent).

- [ ] **Step 3: Implement.** `soffice --headless --convert-to pdf --outdir <tmp> <pptx>` avec `timeout=180` (subprocess, comme `extraction/conversion.py`), `pypdfium2` page par page à 1280 px de large, `filigraner`, JPEG qualité 70, PDF effacé dans un `finally`.

- [ ] **Step 4: Run** — Expected: PASS (le test réel est sauté si LibreOffice manque : le dire dans le ledger).

- [ ] **Step 5: Commit** — « Aperçu : .pptx en images filigranées ».

### Task 4: Tâche `generer` et états de l'aperçu

**Files:**
- Create: `serveur/apercu.py`
- Modify: `serveur/plan.py` (valider met en file ; rouvrir/écritures refusées pendant la fabrication), `serveur/travailleur.py` (`TACHES['generer']`, échec), `serveur/suivi.py` (plan validé → apercu)
- Test: `tests/test_apercu.py`

**Interfaces:**
- Consumes: `construire(..., version)`, `TexteTropLongPlan`, `pptx_en_images`, `soutenance_finale`.
- Produces:
  - `EN_FABRICATION = 'Ton aperçu est en cours de fabrication.'`
  - `fabrication_en_cours(session, commande) -> bool`
  - `lancer(session, commande, version_plan: int) -> None` (n'ajoute pas de 2e tâche si une attend/tourne)
  - `generer(session, tache) -> None` (tâche du travailleur ; `tache.donnees = {'plan': version_plan}`)
  - `etat(session, code) -> dict | None` → `{etat: 'en_cours'|'pret'|'trop_long'|'echec', etapes: [{nom, statut}], fait, total, images: [{n, url}], regenerations, regenerations_max: 2, diapo: ident|None, message}`
  - `autre_version(session, code)`, `modifier(session, code)`, `reessayer(session, code)` → lèvent `PlanRefuse(409, …)` selon la spec.
  - `chemin_image(session, code, n: int) -> Path`

- [ ] **Step 1: Write the failing tests** (fixtures du style `tests/test_plan_api.py` : commande `plan_pret` avec soutenance/analyse/extrait/plan ; `construire` et `pptx_en_images` remplacés par des doubles qui écrivent de faux fichiers)

```python
def test_valider_met_une_tache_en_file(...):        # 1 tâche 'generer', donnees {'plan': version}
def test_double_valider_une_seule_tache(...):
def test_generer_reussi(...):                        # statut apercu_pret, fichiers 'pptx' et 'apercu' enregistrés, etat 'pret' avec N images
def test_generer_trop_long_rouvre_le_plan(...):      # plan valide False, diapo 'd2' bloquee {'raison': 'trop_long'}, statut plan_pret, etat 'trop_long', diapo 'd2'
def test_trop_long_sur_une_partie(...):              # plan['parties'][0]['bloquee'] posé
def test_couverture_trop_longue_echec(...):          # etat 'echec', message thème WhatsApp
def test_plan_change_pendant_la_fabrication(...):    # donnees plan=3, plan.json version 4 -> rien écrit, statut inchangé
def test_rouvrir_refuse_pendant_fabrication(...):    # PlanRefuse 409 EN_FABRICATION
def test_autre_version(...):                         # apercu_pret -> regenerations 1, tâche version 1 ; 3e fois -> 409
def test_anciennes_images_gardees_jusqu_a_la_nouvelle(...)
def test_modifier_efface_et_rouvre(...):             # statut plan_pret, valide False, fichiers effacés, regenerations inchangé
def test_echec_technique_puis_reessayer(...):        # RenduImpossible x ESSAIS_MAX -> etat 'echec' 'La fabrication a échoué.' ; reessayer -> nouvelle tâche, regenerations inchangé
def test_suivi_plan_valide_mene_a_l_apercu(...)
```

- [ ] **Step 2: Run** `pytest tests/test_apercu.py -q` — Expected: FAIL (module absent).

- [ ] **Step 3: Implement.** Avancement dans `apercu.partiel.json` (rôle `apercu_partiel`, écrit avec `moteur.analyse._ecrire`), étapes « Construction des diapos », « Conversion », « Images ». Fichiers d'une version dans `<dossier commande>/apercu/v<regenerations>-<plan version>/` ; les lignes `pptx`/`apercu` de l'ancienne version sont remplacées après réussite seulement. Échec définitif (`_analyse_ratee`-like pour `generer`) : commande laissée `plan_pret`, plan validé, `apercu_partiel` marqué `echec`. `contexte()` de `plan.py` refuse les écritures et `rouvrir` quand `fabrication_en_cours`. `valider` appelle `lancer`.

- [ ] **Step 4: Run** `pytest tests/test_apercu.py tests/test_plan_api.py tests/test_suivi_api.py -q` — Expected: PASS.

- [ ] **Step 5: Commit** — « Aperçu : tâche de fabrication, autre version, modifier, réessayer ».

### Task 5: Routes de l'aperçu

**Files:**
- Modify: `serveur/api.py`
- Test: `tests/test_apercu_api.py`

**Interfaces:**
- Consumes: Task 4.
- Produces: `GET /api/commandes/{code}/apercu`, `GET /api/commandes/{code}/apercu/{n}.jpg`, `POST …/apercu/autre-version`, `POST …/apercu/modifier`, `POST …/apercu/reessayer`. Réponses : l'état (200), `{message}` en 404/409.

- [ ] **Step 1: Write the failing tests:** état en cours / prêt ; image servie en `image/jpeg` ; noms refusés `0.jpg`, `99.jpg`, `1.png`, `..%2F1.jpg` → 404 ; code inconnu et commande expirée → 404 sur chaque route ; autre version 3e fois → 409 « Tu as utilisé tes 2 autres versions. » ; aucune route ne sert de `.pptx`.

- [ ] **Step 2: Run** `pytest tests/test_apercu_api.py -q` — Expected: FAIL (404 partout).

- [ ] **Step 3: Implement** les routes dans `creer_app`, en suivant `_plan`/`PlanRefuse` existants.

- [ ] **Step 4: Run** — Expected: PASS.

- [ ] **Step 5: Commit** — « Aperçu : routes ».

### Task 6: Écran Aperçu

**Files:**
- Create: `site/src/creer/EcranApercu.jsx`, `site/src/creer/EcranApercu.test.jsx`
- Modify: `site/src/creer/api.js`, `site/src/creer/Creer.jsx`, `site/src/creer/creer.css`

**Interfaces:**
- Consumes: routes de la tâche 5.
- Produces: `lireApercu(code)`, `autreVersion(code)`, `modifierPlan(code)`, `reessayerApercu(code)` dans `api.js`.

- [ ] **Step 1: Write the failing tests:** progression (« Images 12 / 28 ») puis vignettes ; interrogation toutes les 3 s jusqu'à `pret`, rafraîchir ne fait aucun POST ; clic sur une vignette ouvre la diapo en grand (dialogue, flèches gauche/droite, Échap ferme) ; « Générer une autre version (2 restantes) » → POST puis progression ; à 2 → texte « Tu as utilisé tes 2 autres versions. » ; « Modifier mon plan » → POST puis écran Plan ; `trop_long` → écran Plan avec la diapo choisie (`/creer/plan?diapo=d2`) ; `echec` → message et « Réessayer » ; phrase sur les transitions ; « Paiement : bientôt ».

- [ ] **Step 2: Run** `npm --prefix site test -- --run src/creer/EcranApercu.test.jsx` — Expected: FAIL.

- [ ] **Step 3: Implement**, même gabarit que `EcranAnalyse.jsx` (interrogation, `role="status"`), vignettes en grille, images `loading="lazy"` avec `alt="Diapo n"`.

- [ ] **Step 4: Run** toute la suite du site `npm --prefix site test -- --run` — Expected: tout PASS.

- [ ] **Step 5: Commit** — « Écran Aperçu ».

### Task 7: Écran Plan — éléments trop longs

**Files:**
- Modify: `site/src/creer/EcranPlan.jsx`, `site/src/creer/EcranPlan.test.jsx`, `moteur/edition.py` (`alertes_plan`), `serveur/plan.py` (valider refuse aussi une partie ou une conclusion `bloquee` ; enregistrer les retire)
- Test: `tests/test_plan_api.py`

- [ ] **Step 1: Write the failing tests:** API : partie `bloquee` → `valider` 409 ; `modifier_partie` retire `bloquee`. Site : `?diapo=d2` sélectionne cette diapo à l'ouverture ; une partie ou la conclusion `trop_long` est en rouge avec le message, et « Valider » est désactivé.

- [ ] **Step 2: Run** les deux suites ciblées — Expected: FAIL.

- [ ] **Step 3: Implement.** `alertes_plan` ajoute `{type: 'trop_long', diapo: ident, message}` ; `vue` expose `bloquee` des parties et de la conclusion.

- [ ] **Step 4: Run** — Expected: PASS.

- [ ] **Step 5: Commit** — « Plan : éléments trop longs signalés après la fabrication ».

### Task 8: Essai complet et README

- [ ] **Step 1:** Relancer API et travailleur, valider un vrai plan dans le navigateur (LibreOffice installé) : l'aperçu arrive, une autre version change la mise en page, « Modifier mon plan » rouvre. Regarder 3 images : filigrane présent, texte lisible.
- [ ] **Step 2:** README : section « L'aperçu (morceau 3c) » (tâche, fichiers, routes, limites).
- [ ] **Step 3:** Suite Python complète en arrière-plan + suite du site — Expected: tout PASS.
- [ ] **Step 4: Commit** — « README : aperçu ».
