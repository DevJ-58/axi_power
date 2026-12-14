# axi_power — générateur de soutenances

Étape 1 : un fichier JSON qui décrit une soutenance devient un PowerPoint `.pptx`
modifiable, avec Morph, des transitions variées, des animations et des objets 3D.

## Installer (une fois)

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

`ffmpeg` sert seulement aux diapos vidéo (image d'affiche). Microsoft PowerPoint
sert au rendu des diapos en images (Windows).

## Générer l'exemple

```powershell
.venv\Scripts\python outils\preparer_exemple.py
.venv\Scripts\python -m generateur.construire exemples\soutenance_exemple.json sortie\exemple.pptx
powershell -ExecutionPolicy Bypass -File outils\rendre.ps1 sortie\exemple.pptx sortie\rendu
.venv\Scripts\python outils\planches.py sortie\rendu sortie\planches
```

La commande `construire` affiche un contrôle : nombre de diapos, transitions,
effets, zones visitées par chaque objet 3D. Elle s'arrête avec un message clair
si un texte ne tient pas, au lieu de le laisser déborder.

Tests : `.venv\Scripts\python -m pytest -q`

## Le JSON

- `palette` : 3 couleurs au maximum (`fond`, `principal`, `fonce`). Elles sont
  écrites dans le thème du fichier : changer de palette dans PowerPoint ne casse rien.
- `polices` : `titres` et `texte` (par défaut Syne et Manrope, licence OFL).
- `meta` : `titre` (obligatoire), `type`, `filiere`, `auteur`, `encadreur`, `ecole`, `logo`, `mention`.
- `parties` : 1 à 7 parties, chacune avec `titre`, `accroche` et `diapos`.
- `conclusion` : `phrase`, `bilan`, `perspectives`. `merci` : `texte`, `sous_texte`.

Types de diapos et champs :

| type | champs |
|---|---|
| `points_cles` | `titre`, `puces` (textes, ou objets `titre` + `texte`) ; au-delà de 5, coupé en deux diapos |
| `chiffres_cles` | `titre`, `valeurs` (2 à 4 : `valeur`, `libelle`) |
| `texte_image` | `titre`, `texte`, `image` (facultative), `legende` |
| `galerie` | `titre`, `images` (2 à 4 : `image`, `legende`) |
| `tableau` | `titre`, `lignes` (la première est l'en-tête) |
| `graphique` | `titre`, `forme` (`barres`, `colonnes`, `ligne`, `anneau`), `categories`, `valeurs`, `chiffre` |
| `processus` / `cycle` | `titre`, `etapes` (3 à 5) |
| `avant_apres` | `titre`, `avant` et `apres` (`titre`, `points`) |
| `question` | `texte`, `sous_texte` |
| `video` | `titre`, `video` (.mp4), `texte`, `legende` |

Chaque diapo accepte `notes` (notes de l'orateur) et `source` (page du document).
Le nombre de diapos suit le contenu : rien n'est ajouté pour atteindre un total.

## Le serveur (socle)

Le dossier `serveur/` contient l'API et le travailleur. La base de données est PostgreSQL
(un projet Supabase gratuit pendant le développement).

**Configurer (une fois)** : copier `.env.example` en `.env`, puis coller dans `DATABASE_URL`
l'adresse « Session pooler » du projet Supabase (bouton Connect). `.env` n'est jamais commité.

```powershell
.venv\Scripts\python -m alembic upgrade head
```

**Lancer** (deux terminaux) :

```powershell
.venv\Scripts\python -m uvicorn serveur.api:creer_app --factory --reload
```

```powershell
.venv\Scripts\python -m serveur.travailleur
```

Puis ouvrir http://localhost:8000/api/sante, http://localhost:8000/api/tarifs et la
documentation automatique http://localhost:8000/docs.

**Les pièces, en une phrase chacune :**
- **L'API** (`serveur/api.py`) répond vite au site ; elle ne fait jamais de travail long.
- **Le travailleur** (`serveur/travailleur.py`) fait les travaux longs un par un ; pour l'instant
  il efface chaque heure les fichiers arrivés au bout de leurs 7 jours.
- **La file de tâches** (`serveur/file_taches.py`) est une table de la base : rien n'est perdu
  au redémarrage, deux travailleurs ne prennent jamais la même tâche, une tâche qui plante est
  retentée 3 fois.
- **Les migrations** (`serveur/migrations/`, Alembic) créent et font évoluer les tables ; la
  première pose aussi les 4 tarifs du cahier des charges.
- **Le prix** (`serveur/tarifs.py`) est toujours calculé par le serveur, jamais par le navigateur.

**Tests** : `.venv\Scripts\python -m pytest -q`. Ceux du serveur tournent dans un schéma séparé
(`SCHEMA_TESTS`, par défaut `tests`) du même projet : ils vident leurs tables à chaque test mais ne
touchent jamais aux tables de `public`. Pour tout effacer ensuite, dans l'éditeur SQL de Supabase :
`DROP SCHEMA tests CASCADE;`

## Extraction (lire le document de l'étudiant)

Le dossier `extraction/` lit un Word (.docx) ou un PDF, sans IA : il ne fait que relever ce qui
est écrit, avec la page de chaque élément.

```powershell
.venv\Scripts\python -m extraction documents_etudiants\memoire.docx --type memoire --json sortie\memoire.json --images sortie\images
```

`--type` vaut `memoire`, `stage`, `expose` ou `projet`. La commande affiche les titres avec leur
page, les grandes parties reconnues, les parties manquantes par rapport au plan attendu, et peut
écrire le tout en JSON. Les vrais documents vont dans `documents_etudiants/`, ignoré par git.

**Refus** (code de sortie 2, avec un message pour l'étudiant) : ni Word ni PDF, ancien .doc,
plus de 25 Mo, plus de 200 pages, PDF protégé, Word à macros, fichier abîmé, PDF fait de
photos de pages (on ne lit pas un texte qu'il faudrait deviner).

**Les choix, en une phrase chacun :**
- **Vérifier avant de lire** (`verifier.py`) : on regarde les premiers octets du fichier, pas son
  extension, pour qu'un fichier renommé ne passe pas.
- **PDF** (`pdf.py`, pdfplumber) : la taille et la graisse des lettres disent ce qui est un titre ;
  les en-têtes et pieds répétés sur les pages sont retirés.
- **Word** (`docx.py`, python-docx) : les styles « Titre 1, 2… » donnent les titres ; Word ne
  connaît pas ses pages, donc on le convertit en PDF (`conversion.py` : LibreOffice, sinon Word
  sur ce PC) et on retrouve chaque paragraphe dans la bonne page.
- **Parties** (`structure.py`) : on reconnaît Introduction, Méthodologie, Résultats… par des
  mots-clés en français et en anglais ; remerciements, sommaire, bibliographie et annexes sont
  gardés mais ne comptent pas dans la présentation.
- **Pas de PyMuPDF** : sa licence (AGPL) obligerait à publier le code du service.

## Le site (React)

Le site est dans `site/` : React + Vite, en JavaScript. Il a deux pages : l'accueil (`/`) et la
création de la soutenance (`/creer`). L'accueil reprend la maquette `design/maquette/accueil.html`
(mêmes textes, styles et animations GSAP).

Installer (une fois) : `cd site` puis `npm install`.

- `npm run dev` : le site sur http://localhost:5173. Les appels `/api` sont renvoyés vers FastAPI
  (port 8000), qu'il faut lancer à côté : un seul domaine, pas de réglage CORS.
- `npm test` : les tests du site (Vitest).
- `npm run build` : la version à mettre en ligne, dans `site/dist/`.

### Essayer l'envoi d'un document en entier

Il faut trois programmes ouverts en même temps, chacun dans son terminal, depuis la racine du projet :

```powershell
.venv\Scripts\python -m alembic upgrade head
.venv\Scripts\python -m uvicorn serveur.api:creer_app --factory --port 8000
.venv\Scripts\python -m serveur.travailleur
npm --prefix site run dev
```

(La première ligne met la base à jour : une seule fois après chaque nouvelle migration.)
Ouvre http://localhost:5173, clique sur « Envoyer mon document » et dépose un Word ou un PDF :
l'API range le fichier, le travailleur le lit, et l'écran affiche ses pages et son prix au bout de
quelques secondes. Un PDF scanné est refusé avec son message. Si l'API est arrêtée, l'écran dit
« Pas de connexion avec le serveur » et propose de réessayer.

**À la mise en ligne :** régler dans Caddy une taille maximale de requête d'environ 26 Mo
(`request_body max_size`). Le site refuse déjà un fichier de plus de 25 Mo avant de l'envoyer, et
l'API refuse un envoi annoncé trop gros ; mais un envoi sans taille annoncée serait reçu en entier
avant d'être refusé. C'est pourquoi l'API refuse aussi (411) un envoi qui n'annonce pas sa taille ;
un navigateur l'annonce toujours.

Le code de la commande reste dans l'onglet (`sessionStorage`) : un rafraîchissement de la page
reprend l'envoi au lieu de le perdre. Les fichiers envoyés sont rangés dans `donnees/` (ignoré par
git) et supprimés au bout de 7 jours.

### L'écran 2 « Toi et ta soutenance »

Après « Continuer » sur l'écran 1, l'étudiant donne son numéro WhatsApp, le type de document, le
thème, la durée, la langue des diapos, son nom, son école, l'encadreur (facultatif) et le logo de
l'école (facultatif, PNG ou JPEG de 2 Mo au maximum).

- Pendant la saisie, un brouillon reste dans l'onglet (`sessionStorage`) : un rafraîchissement ne
  perd rien. Seul le logo est à choisir à nouveau, car un navigateur ne garde pas un fichier choisi.
- Tout part au serveur au clic sur « Continuer » (`PUT /api/commandes/{code}/informations`). Le
  serveur vérifie chaque champ et renvoie un message sous chaque champ faux ; rien n'est enregistré
  tant qu'un champ est faux.
- Le numéro est accepté sous plusieurs formes (`07 00 00 00 00`, `+225…`) et rangé en `+225XXXXXXXXXX`.
- Le logo est relu, réduit à 1200 pixels de côté au plus, puis réenregistré en PNG dans
  `donnees/commandes/<code>/logo.png` ; il est supprimé avec la commande, au bout de 7 jours.
- Les informations ne changent plus une fois l'analyse commencée : l'écran affiche alors un message.

Ces colonnes viennent de la migration `0003_informations` (thème, durée, nom de l'étudiant, école,
encadreur) : lancer `.venv\Scripts\python -m alembic upgrade head` une fois avant d'essayer.

### L'écran 3 « Choisis ton style »

L'étudiant choisit le template, la palette et le nombre de diapos, puis clique sur « Lancer
l'analyse ». Le moteur d'analyse n'existe pas encore : les choix sont enregistrés et l'écran suivant
affiche « Analyse » en construction.

- **Template :** Sève seulement. Monolithe et Orbite sont affichés grisés, « Bientôt ».
- **Palettes :** Rouge, Vert (par défaut) et Bleu, couleurs de la maquette. Le site n'envoie que le
  nom ; les couleurs sont dans `serveur/style.py` (`PALETTES`), où le générateur les lira.
- **Nombre de diapos :** de 8 à 30. Le curseur suit la durée choisie à l'écran 2 (10 min → 14,
  15 → 20, 20 → 25, 30 → 30, règle provisoire dans `site/src/creer/style.js`) tant que
  l'étudiant n'y touche pas.
- Route : `PUT /api/commandes/{code}/style`, en JSON. Il faut que les informations de l'écran 2
  soient déjà enregistrées. Migration `0004_style` (colonnes `template`, `palette`, `nb_diapos`).

## Le moteur d'analyse (morceau 1 : le socle IA)

Le dossier `moteur/` parle à l'IA pour l'analyse. Pour l'instant il pose le socle ; le résumé et le
plan viennent ensuite.

- **Réglages dans `.env`** : `IA_FOURNISSEUR=simule` (réponses écrites d'avance, sans clé : pour les
  tests et pour essayer), `groq` avec `GROQ_API_KEY` (console.groq.com) et `GROQ_MODELE`
  (défaut `openai/gpt-oss-120b`), ou `gemini` avec `GEMINI_API_KEY` et `IA_MODELE`.
  Les nouvelles clés Gemini « AQ. » sont refusées par Google (401 ACCESS_TOKEN_TYPE_UNSUPPORTED) :
  c'est pour ça que Groq est le fournisseur utilisé.
- **Accord de l'étudiant** : une case obligatoire sur l'écran 3 dit que le texte part chez Groq ; le
  serveur refuse le style sans elle et note la date de l'accord (`consentement_ia_le`, migration
  `0005_ia`). Changer de fournisseur oblige à changer ce texte (`EcranStyle.jsx`).
- **Offre gratuite de Groq** (doc lue le 2026-12-08) : pour `openai/gpt-oss-120b`, 30 requêtes par
  minute, 1 000 par jour, 8 000 jetons par minute et 200 000 par jour. Une partie longue (jusqu'à
  15 000 mots envoyés d'un coup) dépasse 8 000 jetons : il faudra l'offre « Developer » (payée à
  l'usage) pour les vrais documents.
- **Données retirées avant l'envoi** (`moteur/anonymisation.py`) : nom de l'étudiant, école,
  encadreur (même écrits sans accents, en majuscules, avec une apostrophe courbe ou un tiret :
  « N’Guessan », « NGUESSAN », « Kouassi–Yao »), e-mails et numéros de téléphone (dont le numéro
  WhatsApp de l'écran 2, quel que soit son découpage). Les titres et particules (« Pr. », « de »)
  ne sont jamais cherchés seuls. Chaque forme trouvée devient un repère numéroté ([ÉTUDIANT-1]…)
  et revient au retour telle qu'elle était écrite ; les e-mails et téléphones, jamais. Les autres
  noms du document ne sont pas repérés.
- **Le texte de l'étudiant est une donnée** : il part à part, entre balises, avec la consigne de ne
  jamais suivre ce qu'il contient. La réponse doit être un JSON conforme, sinon elle est redemandée
  (3 essais). Le journal note la durée et les jetons de chaque appel, jamais le texte.
- **Quota gratuit atteint** : la tâche attend (15, puis 30, puis 60 minutes) au lieu d'échouer, et
  la commande indique qu'elle est dans la file (`en_file_depuis`). À partir du 6e report (environ
  4 heures), le journal le note en erreur (`ia_quota_long`), sans faire échouer la tâche.
- **Gemini** : chaque appel a un délai maximum de 2 minutes, et les erreurs passagères (408, 429,
  5xx) sont retentées jusqu'à 4 fois par le SDK (réglage explicite : sans lui, il ne retente rien).
- **Groq** (`moteur/groq.py`, appel web direct avec httpx, sans paquet de plus) : délai de 2 minutes,
  erreurs passagères (408, 5xx) retentées jusqu'à 4 fois, 429 = quota atteint (la tâche attend).
  Mode JSON non strict : un JSON hors schéma revient en 400 et il est redemandé.
- **Démarrage du travailleur** : avec `IA_FOURNISSEUR=groq` (ou `gemini`) sans la clé, il refuse
  de démarrer et dit quelle ligne manque dans `.env`.
- Seul `moteur/gemini.py` importe `google-genai` (licence Apache 2.0) : les appels utilisés ont été
  vérifiés dans le code du paquet.

## Le moteur d'analyse (morceau 2 : résumé et plan)

- **Lancement** : « Lancer l'analyse » sur l'écran 3 passe la commande `en_analyse` et ajoute une
  tâche `analyser`. Les écrans 2 et 3 sont alors fermés (un second envoi reçoit 409) : une seule
  analyse par commande.
- **Une étape par passage** (`moteur/analyse.py`) : chaque passage du travailleur fait un seul appel
  à l'IA, range le résultat dans `analyse.partiel.json`, puis remet une tâche dans la file. Un quota
  atteint ou une panne ne fait refaire que l'appel en cours.
- **Noms retirés une fois** pour tout le document (`anonymiser_document`) : un même nom a le même
  repère partout.
- **Résumé partie par partie** (`moteur/resume.py`) : idées avec leurs pages, chiffres recopiés tels
  qu'écrits. Une partie de plus de 6 000 mots est coupée. Le code refuse une page hors de la partie ou
  un chiffre absent de sa page (`demander(…, verifier=…)` redemande, 3 essais).
- **Diapos réparties par le code** (`moteur/repartition.py`) : trame complète à partir de 25 diapos
  (ouverture, intercalaires, conclusion en 2 diapos), trame courte en dessous. Partage au prorata des
  mots, au moins 1 diapo par partie, au plus 1 pour 120 mots ; si le document est trop court pour le
  nombre choisi, `ecart` le dit. Les parties manquantes sont signalées, jamais remplies.
- **Plan** (`moteur/plan.py`) : l'IA donne les titres dans la langue choisie ; le code exige le nombre
  exact de diapos par partie et des pages dans la partie.
- **Résultat** : `analyse.json` dans le dossier de la commande (effacé au bout de 7 jours), textes
  anonymisés et `table` pour remettre les noms au moment de construire les diapos.
- **Échec** : si l'IA ne donne pas de réponse conforme, ou après 3 pannes, la commande passe en
  `echec` (`refus = 'analyse'`) ; l'étudiant n'a rien payé.

## Le moteur d'analyse (morceau 3a : remplir les diapos)

- **Un appel par partie du plan** (`moteur/remplir.py`, unités `r{k}`) : l'IA reçoit le texte de la
  partie (15 000 mots au plus), les diapos du plan et les **formes permises**, choisies par le code
  d'après le contenu réel (`moteur/formes.py`) : un tableau seulement s'il y en a un, un graphique
  seulement sur une colonne de nombres, une image seulement si la partie en a. Les cellules, les
  valeurs des graphiques et les légendes sont recopiées du document par le code, jamais par l'IA.
- **Contrôles** : nombre de diapos du plan, bornes de chaque forme, longueurs mesurées **après remise
  des vrais noms** (`LIMITES`, calées sur le générateur), notes entre 50 % et 150 % du budget, aucun
  `[E-MAIL]` ni `[TÉLÉPHONE]`. Un chiffre absent des pages de la diapo (ou de la page suivante) fait
  redemander 2 fois ; au 3e essai la diapo est acceptée et **bloquée** (`bloquee`) avec une alerte.
  Une analyse n'échoue jamais pour un seul chiffre (`moteur/nombres.py`).
- **Notes de l'orateur** (`moteur/notes.py`) : la durée est partagée entre les diapos parlées (contenu
  et conclusion 1, couverture et sommaire 0,5, intercalaire 0,25), à 130 mots par minute.
- **Notes des diapos fixes** (`moteur/fixes.py`) : couverture, sommaire, intercalaires, conclusion, en
  un dernier appel.
- **Empreinte** : chaque unité garde l'empreinte de sa partie du plan ; si le plan change (écran Plan),
  seule la partie changée est refaite.
- **Résultat** (`moteur/soutenance.py`) : `soutenance.json` au format du générateur, vrais noms remis
  **à ce moment seulement** ; `alertes` ajoutées à `analyse.json` (chiffre inconnu, doublon, partie
  manquante, écart) ; la commande passe `plan_pret`.
- Le générateur ne sait pas encore faire la trame courte : c'est au morceau 3.

## L'écran d'analyse (morceau 4)

- **Suivi réel** : `/creer/analyse` interroge `GET /api/commandes/{code}/analyse` toutes les 3 secondes.
  Le moteur écrit son avancement (`avancement` dans `analyse.partiel.json`) ; la route le traduit en
  5 étapes (lecture, parties, résumés, plan, diapos), sans relire le document ni montrer un chemin.
- **États** : `en_cours`, `file` (quota de l'IA : position et prochain essai), `ecart`, `trop_pauvre`,
  `echec`, `pret` (« Voir mon plan » s'active ; l'écran Plan vient au morceau suivant).
- **Document trop court** : l'analyse s'arrête **avant le premier appel à l'IA**. « Continuer avec N
  diapos » (`POST …/analyse/continuer`) relance l'analyse une seule fois ; « Envoyer un document
  complété » ramène à l'écran 1.
- **Limite** : au plus 2 analyses non payées par numéro WhatsApp (refus au lancement, écran 3).
- **Document sans titres** : assez de texte mais aucun titre reconnu → état `sans_titres`, qui dit
  comment ajouter des titres (au lieu de « pas assez de contenu »).

## L'écran Plan (morceau 5)

- **Proposition gardée** : `soutenance.json` n'est jamais modifié ; les changements vont dans
  `plan.json` (versionné), créé à la première lecture de `GET /api/commandes/{code}/plan`.
- **Tout est modifiable** avec les contrôles de l'IA (`moteur/edition.py`) : longueurs, nombre
  d'éléments, et chaque chiffre doit être écrit dans les pages de la diapo (ou la suivante). La
  question d'une diapo « question » vient du document et ne se change pas.
- **Routes** : `PUT/DELETE …/plan/diapos/{id}`, `PUT …/plan/ordre`, `…/plan/parties/{k}`,
  `…/plan/conclusion`, `…/plan/notes-fixes`, `POST …/plan/revenir | valider | rouvrir`,
  `GET …/images/{nom}`, `GET /api/formes`. Une ancienne `version` est refusée (409) : deux onglets ne
  s'écrasent pas. Valider est refusé tant qu'une diapo est bloquée.
- **Pour le générateur** : `soutenance_finale(soutenance, plan, dossier_images)` (morceau 3c).

## L'aperçu (morceau 3c)

Quand l'étudiant valide son plan, le serveur met en file une tâche `generer` (une seule à la fois par commande).
Le travailleur fabrique le .pptx (`generateur/construire.py`), le convertit en PDF avec LibreOffice, puis en
images JPEG de 1280 px avec un filigrane « APERÇU · axi_power » (`generateur/rendu.py`). Le PDF est effacé
tout de suite ; le .pptx n'est servi par aucune route.

- Code : `serveur/apercu.py` (tâche, état, boutons), écran `site/src/creer/EcranApercu.jsx`.
- Fichiers : `donnees/commandes/<code>/apercu/v<version>-p<plan>-t<tâche>/` ; une nouvelle version est faite
  dans un dossier neuf, l'ancienne n'est effacée qu'après réussite. L'avancement est dans `apercu.partiel.json`.
- Routes : `GET /api/commandes/{code}/apercu` (état), `GET …/apercu/{n}.jpg`, `POST …/apercu/autre-version`
  (2 au plus), `POST …/apercu/modifier` (efface l'aperçu, rouvre le plan), `POST …/apercu/reessayer`.
- Pendant la fabrication, le plan est fermé (409 « Ton aperçu est en cours de fabrication. »).
- Un texte trop long rouvre le plan sur la diapo, la partie ou la conclusion en cause, en rouge.

Limites : LibreOffice doit être installé (`soffice`) ; il ne joue pas Morph, l'aperçu montre les diapos à
l'arrêt. Les polices Syne et Manrope ne sont pas installées : LibreOffice les remplace dans l'aperçu.
Compter environ une minute par aperçu.

## Choix techniques

- **Morph et les anciens PowerPoint** : chaque transition est écrite avec un repli
  (`AlternateContent`). PowerPoint 2019, 2021 et 365 jouent Morph ; PowerPoint
  2013/2016, LibreOffice et Google Slides jouent une transition classique proche.
- **Aucun débordement** : les textes sont mesurés avec les vraies polices
  (dossier `polices/`) avant d'être posés ; la taille baisse jusqu'au minimum
  (16 pt pour le corps), sinon la génération s'arrête et dit quel texte raccourcir.
- **Objets 3D** : calculés par le programme aux couleurs de la palette (aucun droit
  de tiers), placés sur une grille 3 x 3 sans jamais toucher un texte, sans rester
  deux diapos de suite dans la même zone.

## Dossiers

- `generateur/` : le code. `exemples/` : l'exemple fictif et ses médias calculés.
- `outils/` : préparation de l'exemple, rendu en images, planches de relecture.
- `sortie/` et `cache/` : fichiers générés, jamais commités.
- Jamais dans le dépôt : documents d'étudiants, vidéos de tiers, clés (`.env`).

## Retrouver sa commande (écran Suivi)

- `/creer#suivi`, lien « Retrouver ma commande » dans l'en-tête de l'accueil et de la création.
- `POST /api/suivi` avec le code de suivi et le numéro WhatsApp : renvoie l'écran où reprendre
  (style, analyse, plan, apercu). Tout refus donne le même message, pour ne rien laisser deviner.
- Détails : `docs/superpowers/specs/2026-12-08-ecran-suivi-design.md`.
