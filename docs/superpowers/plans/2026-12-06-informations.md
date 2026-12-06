# Écran 2 « Toi et ta soutenance » : plan de construction

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** l'étudiant remplit ses informations (numéro, soutenance, couverture, logo) ; elles sont vérifiées et enregistrées par le serveur ; la saisie survit à un rafraîchissement.

**Architecture :** une fonction pure vérifie et nettoie les champs (`serveur/informations.py`), une fonction range les informations et le logo (même règle « aucun fichier sans ligne en base » qu'à l'étape Envoi), une route `PUT` les relie. Côté site, `EcranInfos.jsx` garde un brouillon dans `sessionStorage` et n'envoie qu'au clic sur « Continuer ».

**Tech Stack :** FastAPI, SQLAlchemy 2, Alembic, Pillow ; React + Vite, Vitest + Testing Library.

**Spec :** `docs/superpowers/specs/2026-12-06-informations-design.md`

## Global Constraints

- Numéro : +225 imposé ; 10 chiffres commençant par 01, 05 ou 07 ; espaces, points, tirets retirés ; enregistré `+225XXXXXXXXXX`.
- Type : `memoire`, `rapport_stage`, `expose`, `projet`. Durée : 10, 15, 20 ou 30. Langue : `fr` ou `en`.
- Thème 3 à 90 caractères (vide au départ) ; nom 2 à 80 ; école 2 à 120 ; encadreur facultatif, 80 au plus. Textes : espaces de bord et caractères de contrôle retirés.
- Logo facultatif : PNG ou JPEG, 2 Mo au plus, vrais octets vérifiés ; réenregistré en PNG (retire les métadonnées) ; effacé à `commande.expiration`.
- Messages d'erreur : ceux du tableau de la spec, mot pour mot.
- Modifiable seulement si la commande est prête (pages et prix, pas de refus), au statut `creee`, et non expirée ; sinon 409 avec les messages de la spec.
- Pas de route de lecture des informations. Pas de code parrain.
- Ni documents d'étudiants, ni secrets dans le dépôt. Commits signés `bigflo`, avec la ligne Co-Authored-By.

## Review Focus

1. **Logo piégé :** une image énorme en pixels (bombe de décompression) ou un fichier qui n'est qu'en apparence un PNG. Refus clair, rien sur le disque, serveur pas bloqué. Testé à la Task 2.
2. **Logo remplacé ou retiré plusieurs fois :** jamais deux logos sur le disque, jamais un fichier sans ligne en base, même si la base échoue au moment d'enregistrer. Testé à la Task 2.
3. **Envoi de 300 Mo sur la route des informations :** refusé avant réception, comme pour le document. Testé à la Task 2.
4. **Numéro tapé de façons variées** (`07 00 00 00 00`, `07.00.00.00.00`, `+225 0700000000`) : accepté et rangé sous une seule forme. Testé à la Task 1.
5. **Rafraîchissement pendant la saisie, puis nouvelle commande :** le brouillon revient, le logo est à rechoisir et l'écran le dit. Testé à la Task 3.

---

### Task 1 : vérifier les champs et les ranger en base

**Files :** créer `serveur/informations.py`, `serveur/migrations/versions/0003_informations.py` ; modifier `serveur/modeles.py`. Test : `tests/test_infos_champs.py`.

**Interfaces :**
- Produces : `MESSAGES_CHAMPS: dict[str, str]` (clé = nom de champ).
- Produces : `verifier_informations(champs: dict[str, str | None]) -> tuple[dict, dict[str, str]]` : renvoie `(propres, erreurs)`. Clés d'entrée et de sortie : `whatsapp, type_document, theme, duree, langue, nom_etudiant, ecole, encadreur`. `propres['duree']` est un `int`, `propres['encadreur']` est `None` si vide.
- Produces : colonnes `Commande.theme String(90)`, `duree Integer`, `nom_etudiant String(80)`, `ecole String(120)`, `encadreur String(80)`, toutes nullables.

- [ ] **Étape 1 : tests qui échouent :**

```python
BON = {'whatsapp': '07 00 00 00 00', 'type_document': 'memoire', 'theme': 'Irriguer juste',
       'duree': '15', 'langue': 'fr', 'nom_etudiant': 'Awa Koné', 'ecole': 'INP-HB', 'encadreur': ''}

def test_formulaire_complet(): propres, erreurs = verifier_informations(BON); assert erreurs == {}
    # propres['whatsapp'] == '+2250700000000', propres['duree'] == 15, propres['encadreur'] is None
@pytest.mark.parametrize('saisie', ['0700000000', '07.00.00.00.00', '07-00-00-00-00', '+225 07 00 00 00 00', '2250700000000'])
def test_numero_formes_acceptees(saisie): ...  # → '+2250700000000'
@pytest.mark.parametrize('saisie', ['070000000', '2700000000', '0800000000', '07000000000', 'abc', ''])
def test_numero_refuse(saisie): ...  # erreurs['whatsapp'] == MESSAGES_CHAMPS['whatsapp']
def test_regles_des_textes(): ...  # thème 'ab' refusé, 90 car. accepté, 91 refusé ; nom ' ' refusé ; école 1 car. refusée ; encadreur 81 refusé
def test_choix_fermes(): ...  # type 'these', durée '25', langue 'de' → erreurs sur ces trois champs
def test_caracteres_de_controle_retires(): ...  # thème 'Irriguer\x00 juste\n' → 'Irriguer juste'
def test_colonnes_en_base(session_test): ...  # Commande avec theme, duree, nom_etudiant, ecole, encadreur → relue identique
```

- [ ] **Étape 2 :** `.venv/Scripts/python -m pytest tests/test_infos_champs.py -q`. Attendu : échec (module absent).
- [ ] **Étape 3 :** écrire `verifier_informations`, la migration `0003_informations` (down_revision `0002_envoi`) et les colonnes. Une règle `\x00` à `\x1f` remplacée par un espace puis espaces multiples réduits.
- [ ] **Étape 4 :** relancer ; puis `alembic upgrade head` sur la base de développement. Attendu : réussite, `alembic current` → `0003_informations (head)`.
- [ ] **Étape 5 :** commiter `Informations : vérification des champs et colonnes de la commande`.

### Task 2 : la route d'enregistrement et le logo

**Files :** modifier `serveur/informations.py`, `serveur/api.py`. Test : `tests/test_infos_api.py`.

**Interfaces :**
- Consumes : `verifier_informations`, `effacer_envoi` (Envoi), `Fichier`, `Commande`.
- Produces : `LOGO_MAX = 2 * 1024 * 1024`, `PIXELS_LOGO_MAX = 25_000_000`, `class LogoRefuse(ValueError)` (message de la spec).
- Produces : `preparer_logo(octets: bytes) -> bytes` : PNG ou JPEG lu par Pillow (format vérifié, `width*height <= PIXELS_LOGO_MAX` contrôlé **avant** de décoder les pixels), rendu en PNG ; sinon `LogoRefuse`.
- Produces : `class CommandeFermee(Exception)` avec `.message` ; `enregistrer_informations(session, dossier, commande, propres, logo: bytes | None, retirer_logo: bool) -> None`. Elle lève `CommandeFermee` (pas prête / analyse lancée / expirée, messages de la spec), écrit `logo.png` via un fichier temporaire puis renommage, remplace la ligne `Fichier` de rôle `logo` (supprimer_le = `commande.expiration`) et efface l'ancien fichier ; en cas d'exception, aucun fichier nouveau ne reste.
- Produces : `PUT /api/commandes/{code}/informations` (multipart : champs de la Task 1 en `Form`, `logo: UploadFile | None`, `retirer_logo: bool = False`) → 200 `{'enregistre': True, 'logo': bool}` ; 422 `{'erreurs': {champ: message}}` (le logo sous la clé `logo`) ; 404 `{'message': 'Commande introuvable.'}` ; 409 `{'message': …}`. Le commit qui échoue efface le nouveau logo (comme à l'Envoi).
- Produces : l'intercepteur de taille couvre aussi cette route : longueur annoncée > `LOGO_MAX + MARGE_MULTIPART` → 413 `{'erreurs': {'logo': MESSAGES_CHAMPS['logo']}}`.

- [ ] **Étape 1 : tests qui échouent** (commande prête fabriquée en base avec pages 34, prix 5000) :

```python
def test_enregistrement_complet(client, commande_prete): ...  # 200 ; en base : whatsapp '+2250700000000', duree 15…
def test_erreurs_champ_par_champ_et_rien_d_enregistre(client, commande_prete): ...  # 422, clés whatsapp et theme ; base inchangée
def test_logo_png_et_jpeg_acceptes_rendus_en_png(client, commande_prete, tmp_path): ...  # logo.png existe, ligne Fichier rôle logo, supprimer_le == expiration
def test_faux_png_refuse(client, commande_prete, tmp_path): ...  # b'\x89PNG' + du texte → 422 logo ; aucun fichier logo
def test_logo_trop_gros_ou_trop_de_pixels(client, commande_prete): ...  # 2 Mo + 1 → 422 ; image 6000×6000 → 422
def test_logo_remplace_puis_retire(client, commande_prete, tmp_path): ...  # 1 seul logo et 1 seule ligne après remplacement ; après retirer_logo : 0 et 0
def test_panne_de_base_ne_laisse_pas_de_logo(client, commande_prete, tmp_path, monkeypatch): ...  # Session.commit lève → aucun logo.png
def test_commande_fermee(client, ...): ...  # refusée, en lecture, statut en_analyse, expirée → 409 et le bon message
def test_code_inconnu(client): ...  # 404
def test_envoi_annonce_trop_gros(client, commande_prete): ...  # content-length 300 Mo → 413, clé logo
```

- [ ] **Étape 2 :** `.venv/Scripts/python -m pytest tests/test_infos_api.py -q`. Attendu : échec.
- [ ] **Étape 3 :** écrire `preparer_logo`, `enregistrer_informations`, la route et l'extension de l'intercepteur.
- [ ] **Étape 4 :** relancer, plus `tests/test_envoi_api.py`. Attendu : réussite.
- [ ] **Étape 5 :** commiter `Informations : l'API enregistre le formulaire et le logo de l'école`.

### Task 3 : l'écran « Toi et ta soutenance »

**Files :** créer `site/src/creer/EcranInfos.jsx`, `site/src/creer/EcranInfos.test.jsx`, `site/src/creer/brouillon.js` ; modifier `site/src/creer/api.js`, `Creer.jsx`, `Fiche.jsx`, `EcranEnvoi.jsx` (bouton « Continuer » inchangé).

**Interfaces :**
- Consumes : `PUT /api/commandes/{code}/informations` (Task 2) ; `HorsLigne`, `MESSAGE_SERVEUR`, `sessionStorage['axi_commande']` (Envoi).
- Produces : `api.js` : `enregistrerInformations(code, champs, logo, retirerLogo) -> Promise<{logo}>` ; lève `ErreursChamps {erreurs}` sur 422 ou 413, `CommandeFermee {message}` sur 409, `CommandeIntrouvable` sur 404, `HorsLigne` comme à l'Envoi.
- Produces : `brouillon.js` : `lireBrouillon() -> {code, champs, logoEnregistre}` et `ecrireBrouillon(code, champs, logoEnregistre)` sous la clé `sessionStorage['axi_infos']` (un seul brouillon : une nouvelle commande reprend les champs).
- Produces : route `/creer/informations` → `<EcranInfos/>` ; `/creer/style` → « Étape suivante en construction » ; l'en-tête met l'étape 3 en cours sur `/creer/style`.
- Écran : le balisage de la maquette (`e-infos`) sans le bloc parrain ; champs contrôlés ; compteur « n / 90 » sous le thème ; indication « Le titre de ton mémoire ou de ton exposé. » ; erreurs sous chaque champ avec la classe `champ faux`, focus sur le premier champ en erreur ; logo : « Choisis à nouveau ton logo » si le brouillon dit qu'un logo avait été choisi mais pas enregistré, « Logo enregistré » + bouton « Retirer » s'il est enregistré ; « Continuer » désactivé pendant l'envoi ; « Retour » → `/creer`. Sans `axi_commande` → redirection vers `/creer`. La fiche affiche le type choisi.

- [ ] **Étape 1 : tests qui échouent** (`fetch` simulé) :

```jsx
test('saisie puis Continuer : envoi et passage au style', ...)       // PUT avec les champs, puis « Étape suivante en construction »
test('erreurs du serveur sous les bons champs', ...)                 // 422 whatsapp + theme → deux messages, champs en .faux, focus sur le numéro
test('brouillon repris après rafraîchissement, logo à rechoisir', ...) // démonter, remonter : valeurs revenues ; « Choisis à nouveau ton logo »
test('nouvelle commande : les champs reviennent', ...)                // brouillon d'un autre code → nom et numéro préremplis
test('commande fermée : message du serveur', ...)                    // 409 → alerte avec le message
test('hors ligne : message et brouillon gardé', ...)
test('sans commande : retour à l écran 1', ...)
test('thème : compteur 0 / 90 puis 14 / 90', ...)
```

- [ ] **Étape 2 :** `npm --prefix site test`. Attendu : échec.
- [ ] **Étape 3 :** écrire `brouillon.js`, `enregistrerInformations`, `EcranInfos.jsx`, les routes.
- [ ] **Étape 4 :** `npm --prefix site test` et `npm --prefix site run lint` réussissent ; dans le navigateur, l'écran ressemble à la maquette (téléphone et ordinateur).
- [ ] **Étape 5 :** commiter `Site : l'écran Toi et ta soutenance enregistre les informations`.

### Task 4 : essai réel, README et revue

**Files :** modifier `README.md`.

- [ ] **Étape 1 :** API, travailleur et site lancés (sans changer de branche pendant qu'ils tournent). Déposer un document de `documents_etudiants/`, remplir l'écran 2 avec un logo PNG, rafraîchir en cours de saisie, provoquer une erreur de numéro, enregistrer, revenir avec « Retour ». Vérifier en base les colonnes et le logo sur le disque. Ne rien copier de ces documents dans le dépôt.
- [ ] **Étape 2 :** toute la suite : `.venv/Scripts/python -m pytest -q` et `npm --prefix site test`. Attendu : tout réussit.
- [ ] **Étape 3 :** README (ce que fait l'écran 2, la migration 0003) ; commiter `Informations : README et essai réel`.
- [ ] **Étape 4 :** revue finale indépendante de la branche (modèle le plus capable), corrections, puis fusion avec l'accord de Bigflo.
