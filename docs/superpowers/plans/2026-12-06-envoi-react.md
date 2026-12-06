# Étape Envoi : plan de réalisation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal :** l'étudiant dépose son Word ou son PDF sur le vrai site React, et voit son vrai nombre de pages et son vrai prix, ou le message de refus.

**Architecture :** FastAPI reçoit le fichier, le range en privé et crée une commande et une tâche. Le travailleur lit le document (`extraction.extraire`) et calcule le prix. Le site React interroge l'état de l'envoi toutes les 1,5 s. Pendant le développement, Vite renvoie `/api` vers FastAPI.

**Tech Stack :** FastAPI, SQLAlchemy 2, Alembic, python-multipart, pytest · React 19, Vite, React Router, GSAP, Lenis, Vitest, Testing Library.

**Spec :** `docs/superpowers/specs/2026-12-06-envoi-react-design.md` (conception mère : `2026-12-06-systeme-axi-power-design.md`).

## Global Constraints

- Aucun document d'étudiant, aucune clé et aucune vidéo de tiers dans le dépôt ; secrets dans `.env`.
- L'API ne fait jamais de travail long : la lecture du document se fait dans le travailleur.
- Le prix est calculé par le serveur (`serveur.tarifs.prix_pour`), jamais par le navigateur.
- L'étudiant ne voit jamais de message technique : seulement les messages de `extraction.refus.MESSAGES` ou un message d'erreur rédigé.
- L'API ne renvoie jamais le contenu du document ni le chemin du fichier sur le disque.
- Fichiers supprimés au bout de 7 jours (`Fichier.supprimer_le`).
- Taille maximale : 25 Mo (`extraction.verifier.TAILLE_MAX`).
- Textes du site en français, apparence identique à `design/maquette/accueil.html` et à l'écran 1 de `design/maquette/parcours.html`.
- Python : toujours `.venv/Scripts/python`. Commits : `-c user.name=bigflo -c user.email=bigflo@axi-power.local`, message terminé par `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. **Envoi coupé ou abusif :** un fichier de plusieurs centaines de Mo envoyé quand même. L'API arrête la lecture à 25 Mo + 1 octet, sans tout charger en mémoire, et ne laisse aucun fichier derrière elle. Testé à la Task 2.
2. **Lecture qui échoue 3 fois** (conversion impossible) : l'écran ne reste pas bloqué sur « lecture ». L'état devient `echec` avec un message pour réessayer. Testé à la Task 3.
3. **Code de suivi inventé ou deviné :** un code inconnu renvoie 404 sans indice, et le code est assez long (12 caractères sur 32 symboles). Testé aux Tasks 1 et 2.
4. **Rafraîchissement de la page pendant la lecture :** l'écran reprend l'envoi en cours grâce à `sessionStorage`. Testé à la Task 5.
5. **Serveur injoignable** pendant l'envoi ou l'attente : l'écran le dit, sans planter. Testé à la Task 5.

---

## Structure des fichiers

```
serveur/codes.py                  nouveau : code de suivi AXI-XXXX-XXXX-XXXX
serveur/envois.py                 nouveau : réception du fichier, état de l'envoi (fonctions pures + session)
serveur/api.py                    modifié : POST /api/commandes, GET /api/commandes/{code}/envoi
serveur/travailleur.py            modifié : tâche lire_document
serveur/modeles.py                modifié : champs de Commande
serveur/migrations/versions/0002_envoi.py   nouveau
tests/test_envoi_*.py             nouveaux
site/                             nouveau : application React + Vite
  package.json, vite.config.js, index.html
  public/medias/                  copie de design/maquette/medias
  src/main.jsx, src/App.jsx       routes / et /creer
  src/accueil/Accueil.jsx, accueil.css, animations.js
  src/creer/Creer.jsx, creer.css, EcranEnvoi.jsx, api.js, EcranEnvoi.test.jsx
  src/commun/Logo.jsx
```

---

### Task 1 : base de données de l'envoi et code de suivi

**Files :** créer `serveur/codes.py`, `serveur/migrations/versions/0002_envoi.py` ; modifier `serveur/modeles.py`. Test : `tests/test_envoi_base.py`.

**Interfaces :**
- Produces : `nouveau_code() -> str` au format `AXI-XXXX-XXXX-XXXX`, alphabet `ALPHABET = '23456789ABCDEFGHJKLMNPQRSTUVWXYZ'` (32 symboles, sans 0, O, 1, I), tiré avec `secrets`.
- Produces : dans `Commande`, `whatsapp`, `type_document` et `langue` deviennent `str | None` ; nouveaux champs `nom_fichier: str | None` (String(255)), `taille: int | None` (octets), `refus: str | None` (String(20), une clé de `extraction.refus.MESSAGES`).

- [ ] **Étape 1 : écrire les tests qui échouent.**

```python
def test_code_format_et_alphabet():
    for _ in range(200):
        c = nouveau_code()
        assert re.fullmatch(r'AXI-[23456789A-HJ-NP-Z]{4}-[23456789A-HJ-NP-Z]{4}-[23456789A-HJ-NP-Z]{4}', c)
    assert len({nouveau_code() for _ in range(1000)}) == 1000

def test_commande_sans_whatsapp(session_test):
    c = Commande(code=nouveau_code(), statut=StatutCommande.creee, nom_fichier='m.pdf', taille=1200,
                 expiration=datetime.now(UTC) + timedelta(days=7))
    session_test.add(c); session_test.flush()
    assert c.id and c.whatsapp is None and c.refus is None
```

- [ ] **Étape 2 :** lancer `.venv/Scripts/python -m pytest tests/test_envoi_base.py -q`. Attendu : échec (`serveur.codes` introuvable).
- [ ] **Étape 3 :** écrire `codes.py`, la migration `0002_envoi` (`down_revision = '0001_socle'` ; `alter_column` nullable=True pour les trois colonnes, `add_column` pour les trois nouvelles ; `downgrade` inverse) et les champs du modèle.
- [ ] **Étape 4 :** relancer les tests. Attendu : réussite. Relancer aussi `tests/test_socle_*.py`.
- [ ] **Étape 5 :** commiter `Envoi : commande sans numéro au départ, nom et taille du fichier, code de suivi`.

---

### Task 2 : recevoir le fichier et dire où en est l'envoi

**Files :** créer `serveur/envois.py` ; modifier `serveur/api.py`, `requirements.txt` (+ `python-multipart>=0.0.9`), `serveur/reglages.py` si besoin. Test : `tests/test_envoi_api.py`.

**Interfaces :**
- Consumes : `nouveau_code()`, `Commande`, `Fichier`, `ajouter_tache`, `extraction.verifier.verifier_fichier`, `TAILLE_MAX`, `FichierRefuse`, `serveur.tarifs.prix_pour`.
- Produces : `creer_app(fabrique: sessionmaker | None = None, dossier: Path | None = None) -> FastAPI`.
- Produces : dans `serveur/envois.py`, `enregistrer_envoi(session, dossier: Path, nom: str, flux) -> Commande` (lève `FichierRefuse`, ne laisse rien en cas de refus) et `etat_envoi(session, code: str) -> dict | None` (les réponses ci-dessous). Sans `dossier`, il prend `charger_reglages().dossier_donnees`.
- Produces : `POST /api/commandes` (multipart, champ `fichier`) :
  - `201 {"code": str}` ;
  - `413 {"raison": "taille", "message": ...}` au-delà de `TAILLE_MAX` ;
  - `422 {"raison": ..., "message": ...}` pour tout `FichierRefuse` de `verifier_fichier` ;
  - dans les deux refus, aucun fichier ni ligne en base ne reste.
  - Le fichier est écrit par morceaux de 1 Mio dans `dossier/commandes/<code>/source.<pdf|docx>`, d'abord sous un nom temporaire, puis renommé après vérification.
  - Crée `Commande(statut=creee, nom_fichier=<nom d'origine, chemin retiré, 255 car. max>, taille, expiration=+7 j)`, `Fichier(role='source', supprimer_le=+7 j)` et la tâche `lire_document` avec `donnees={'source': <chemin absolu>}`.
- Produces : `GET /api/commandes/{code}/envoi` :
  - `{"etat": "lecture", "nom_fichier", "taille"}` tant que la tâche n'est pas faite ;
  - `{"etat": "pret", "nom_fichier", "taille", "pages", "prix", "tarifs": [{"pages_min","pages_max","prix"}]}` ;
  - `{"etat": "refuse", "nom_fichier", "taille", "raison", "message"}` si `commande.refus` ;
  - `{"etat": "echec", "nom_fichier", "taille", "message": "On n'a pas réussi à lire ton fichier. Réessaie dans quelques minutes, ou écris-nous sur WhatsApp."}` si la tâche `lire_document` est en `echec` ;
  - `404 {"message": "Commande introuvable."}` pour un code inconnu.

- [ ] **Étape 1 : écrire les tests qui échouent** (client `TestClient(creer_app(fabrique_test, tmp_path))`, documents de `tests/fabrique_docs.py`) :

```python
def test_envoi_pdf_accepte(client, tmp_path, fabrique_test): ...
    # 201, code au bon format ; fichier source.pdf présent ; commande creee, nom_fichier 'memoire.pdf' ;
    # Fichier role source supprimer_le ≈ +7 j ; une tâche lire_document avec donnees['source']
def test_envoi_etat_lecture_sans_chemin(client): ...   # etat lecture ; aucune clé contenant un chemin ou 'source'
def test_envoi_trop_gros(client, tmp_path): ...        # TAILLE_MAX + 1 octets → 413 raison taille ; dossier commandes vide ; 0 commande
def test_envoi_mauvais_type(client, tmp_path): ...     # 'bonjour' en .pdf → 422 raison type ; rien ne reste
def test_nom_de_fichier_nettoye(client): ...           # nom '../../etc/x.pdf' → nom_fichier 'x.pdf'
def test_code_inconnu(client): ...                     # GET /api/commandes/AXI-2222-2222-2222/envoi → 404
def test_etat_pret_et_refuse_et_echec(client, fabrique_test): ...
    # en modifiant la commande et la tâche en base : pret (pages 34 → prix 5000, 4 tarifs), refuse (message scanne), echec
```

- [ ] **Étape 2 :** lancer `.venv/Scripts/python -m pytest tests/test_envoi_api.py -q`. Attendu : échec.
- [ ] **Étape 3 :** installer `python-multipart`, écrire `envois.py` (`enregistrer_envoi(session, dossier, nom, flux) -> Commande` et `etat_envoi(session, code) -> dict | None`), puis les deux routes dans `api.py`.
- [ ] **Étape 4 :** relancer. Attendu : réussite, et `tests/test_socle_api.py` toujours vert.
- [ ] **Étape 5 :** commiter `Envoi : l'API reçoit le document et dit où en est sa lecture`.

---

### Task 3 : lire le document dans le travailleur

**Files :** modifier `serveur/travailleur.py`. Test : `tests/test_envoi_lecture.py`.

**Interfaces :**
- Consumes : `extraction.extraire(chemin, dossier_images, dossier_travail)`, `FichierRefuse`, `prix_pour`, `PagesHorsLimite`.
- Produces : `lire_document(session, tache) -> None`, enregistrée dans `TACHES['lire_document']`.
  - Elle lit `tache.donnees['source']` et écrit `extrait.json` (via `DocumentExtrait.vers_dict`) et les images dans `<dossier de la source>/images/`. Les deux sont enregistrés comme `Fichier` (rôles `extrait` et `images`) avec suppression dans 7 jours.
  - Elle pose `commande.pages` et `commande.prix`.
  - Sur `FichierRefuse`, elle pose `commande.refus = e.raison` et `commande.statut = echec` ; la tâche est **terminée**, pas en échec (le refus n'est pas une panne).
  - Sur `PagesHorsLimite`, elle pose `refus = 'pages'`.
  - Toute autre erreur (`ConversionImpossible`…) remonte : la file retente 3 fois.

- [ ] **Étape 1 : écrire les tests qui échouent :**

```python
def test_lecture_pdf_donne_pages_et_prix(fabrique_test, tmp_path): ...
    # envoi d'un PDF de 3 pages par enregistrer_envoi, puis executer_une → pages 3, prix 3000, extrait.json lisible
def test_lecture_pdf_scanne_refuse(fabrique_test, tmp_path): ...
    # faire_pdf_image → refus 'scanne', statut echec, tâche faite ; GET envoi → refuse + message scanne
def test_lecture_conversion_impossible_retentee(fabrique_test, tmp_path, monkeypatch): ...
    # extraire lève ConversionImpossible → tâche en attente (essai 1) ; après 3 essais → GET envoi etat echec
```

- [ ] **Étape 2 :** lancer `.venv/Scripts/python -m pytest tests/test_envoi_lecture.py -q`. Attendu : échec.
- [ ] **Étape 3 :** écrire `lire_document`.
- [ ] **Étape 4 :** relancer. Attendu : réussite, plus `tests/test_socle_travailleur.py`.
- [ ] **Étape 5 :** commiter `Envoi : le travailleur lit le document, compte les pages et calcule le prix`.

---

### Task 4 : le site React et l'accueil

**Files :** créer `site/` (voir la structure). Copier `design/maquette/medias/` dans `site/public/medias/`. Modifier `.gitignore` (`site/node_modules/`, `site/dist/`) et `README.md` (section « Le site »). Test : `site/src/App.test.jsx`.

**Interfaces :**
- Produces : `npm run dev` (port 5173, proxy `/api` → `http://127.0.0.1:8000`), `npm test` (Vitest, jsdom), `npm run build`.
- Produces : routes `/` → `<Accueil/>` et `/creer` → `<Creer/>`. Les liens de l'accueil « Envoyer mon document » et « Créer ma soutenance » mènent à `/creer` ; « Suivre ma commande » mène à `/creer#suivi` (écran à venir : il affiche « en construction »). Le logo de `/creer` mène à `/`.
- **Accueil :** le CSS de la maquette est copié tel quel dans `accueil.css`. Le balisage passe en JSX sans changement de texte. Le script devient `animations.js` (`demarrerAnimations(racine) -> () => void`), appelé dans un `useEffect` via `gsap.context` pour que tout soit nettoyé en quittant la page. GSAP, ScrollTrigger et Lenis viennent de npm.

- [ ] **Étape 1 :** créer l'appli (`npm create vite@latest site -- --template react`), installer `react-router-dom gsap lenis` et, en développement, `vitest jsdom @testing-library/react @testing-library/jest-dom @testing-library/user-event`.
- [ ] **Étape 2 : test qui échoue :**

```jsx
test('l accueil mène à la création', async () => {
  render(<MemoryRouter><App/></MemoryRouter>)
  const liens = screen.getAllByRole('link', {name: /Envoyer mon document/})
  expect(liens.length).toBeGreaterThanOrEqual(2)
  liens.forEach(l => expect(l).toHaveAttribute('href', '/creer'))
  expect(screen.queryByText(/maquette/i)).toBeNull()
})
```

- [ ] **Étape 3 :** lancer `npm test` dans `site/`. Attendu : échec. Puis porter l'accueil et les routes (dans jsdom, `demarrerAnimations` ne doit pas planter : `matchMedia` absent → mode calme).
- [ ] **Étape 4 :** `npm test` réussit ; `npm run build` réussit ; dans le navigateur, `npm run dev`, l'accueil ressemble à la maquette (capture d'écran comparée à `accueil.html`, en haut de page et après défilement jusqu'aux tarifs).
- [ ] **Étape 5 :** commiter `Site : application React, accueil repris de la maquette`.

---

### Task 5 : l'écran « Ton document » branché

**Files :** créer `site/src/creer/Creer.jsx`, `creer.css`, `EcranEnvoi.jsx`, `api.js`, `EcranEnvoi.test.jsx`.

**Interfaces :**
- Consumes : `POST /api/commandes`, `GET /api/commandes/{code}/envoi` (Task 2).
- Produces : `api.js` : `envoyerDocument(fichier) -> Promise<{code}>` (lève `ErreurEnvoi {raison, message}` sur 413/422, `HorsLigne` si `fetch` échoue) et `lireEnvoi(code) -> Promise<etat>`.
- Produces : `<EcranEnvoi/>` avec les états de la maquette :
  - **vide** : zone de dépôt (glisser-déposer et choix de fichier, `.docx,.pdf`) ;
  - **lecture** : nom du fichier, « Lecture du fichier… », squelette ;
  - **pret** : nom, « N pages, X Mo », tableau des tarifs avec la ligne du document en évidence, « Continuer » actif ;
  - **refuse** et **echec** : alerte avec le message du serveur, bouton « Envoyer un autre fichier » ;
  - **hors ligne** : « Pas de connexion avec le serveur. Vérifie ta connexion et réessaie. ».
  - Interrogation toutes les 1 500 ms tant que l'état est `lecture`, arrêt après 3 minutes avec le message « La lecture prend plus de temps que prévu. Réessaie dans quelques minutes. ».
  - Le code est gardé dans `sessionStorage['axi_commande']` et l'écran le reprend au chargement.
  - « Continuer » mène à `/creer/informations`, qui affiche « Étape suivante en construction ».
- Le CSS reprend celui de `parcours.html` (base, en-tête avec étapes, écran 1, fiche de commande), sans la barre de revue.

- [ ] **Étape 1 : tests qui échouent** (`fetch` simulé avec `vi.fn`, horloge simulée avec `vi.useFakeTimers`) :

```jsx
test('dépôt → lecture → prix', ...)          // POST puis GET lecture puis GET pret (34 pages, 5000) : « 5 000 FCFA » en évidence, Continuer actif
test('refus du serveur', ...)                // 422 type → message affiché, bouton « Envoyer un autre fichier » ramène à vide
test('PDF scanné refusé à la lecture', ...)  // GET refuse → message scanne
test('serveur injoignable', ...)             // fetch rejette → message hors ligne
test('reprise après rafraîchissement', ...)  // sessionStorage contient un code → GET appelé sans nouveau dépôt
test('lecture trop longue', ...)             // lecture pendant 3 min simulées → message de délai, interrogation arrêtée
```

- [ ] **Étape 2 :** `npm test`. Attendu : échec.
- [ ] **Étape 3 :** écrire `api.js`, `EcranEnvoi.jsx`, `Creer.jsx`, `creer.css`.
- [ ] **Étape 4 :** `npm test` réussit.
- [ ] **Étape 5 :** commiter `Site : l'écran Ton document envoie le fichier et affiche les pages et le prix`.

---

### Task 6 : essai réel, README et revue

**Files :** modifier `README.md` (comment lancer les trois programmes ensemble). Créer `.claude/launch.json` local (non commité) pour le navigateur.

- [ ] **Étape 1 :** lancer `alembic upgrade head` sur la base de développement, FastAPI (port 8000), le travailleur et `npm run dev`.
- [ ] **Étape 2 :** dans le navigateur : accueil → « Envoyer mon document » → déposer chaque fichier de `documents_etudiants/` → noter pages et prix affichés, et comparer avec `python -m extraction`. Puis un PDF scanné fabriqué → message de refus. Puis FastAPI arrêté → message hors ligne. Ne rien copier de ces documents dans le dépôt.
- [ ] **Étape 3 :** toute la suite : `.venv/Scripts/python -m pytest -q` et `npm test` dans `site/`. Attendu : tout réussit.
- [ ] **Étape 4 :** commiter `Envoi : README et essai réel`, puis revue finale indépendante de la branche (modèle le plus capable).
