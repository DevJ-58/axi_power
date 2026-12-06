# Étape « Informations » : l'écran 2 « Toi et ta soutenance »

**Statut :** à valider par Bigflo.
**Conception mère :** `2026-12-06-systeme-axi-power-design.md` (partie 3, point 2).
**Étape précédente :** `2026-12-06-envoi-react-design.md` (l'écran 1 donne le code de commande, les pages et le prix).

## Pourquoi

Après l'écran 1, la commande existe : un document, un nombre de pages, un prix. L'écran 2 recueille
ce qui va sur la couverture et guide le plan : qui est l'étudiant, quelle soutenance, combien de temps.
Le numéro WhatsApp sert aussi à retrouver la commande (écran « Suivi », plus tard). Pas de compte.

**Réussite :** l'étudiant remplit le formulaire, clique « Continuer », et ses informations sont
enregistrées sur le serveur. S'il rafraîchit la page en cours de saisie, il ne perd rien. S'il se
trompe (numéro incomplet, champ obligatoire vide, logo qui n'est pas une image), le champ concerné
le lui dit.

## Dedans, et pas dedans

**Dedans :**
- le formulaire de la maquette (`design/maquette/parcours.html`, section `e-infos`), **sans** le
  bloc « Un ami t'a envoyé ? » ;
- l'envoi du logo de l'école (facultatif) ;
- une route d'enregistrement et une route de lecture côté serveur ;
- « Continuer » mène à `/creer/style`, qui affiche « Étape suivante en construction » ; « Retour »
  ramène à l'écran 1, qui affiche à nouveau pages et prix.

**Pas dedans :**
- **le code parrain** : il arrive à l'étape 6 (parrainage), quand les codes existeront et que le
  serveur pourra calculer la remise (choix de Bigflo) ;
- la limite « 2 analyses non payées par numéro » : elle sera vérifiée à l'écran d'analyse, qui
  lance les analyses ;
- l'écran « Suivi » et l'écran 3 « Style ».

**À ne pas rater (échecs même si « ça marche ») :** un logo d'étudiant visible par quelqu'un d'autre
ou gardé plus de 7 jours ; une information inventée par le système (le thème deviné, par exemple) ;
un message technique montré à l'étudiant ; une saisie perdue par un rafraîchissement.

## Approches considérées

1. **Tout est envoyé au clic sur « Continuer », brouillon gardé dans le navigateur** (choisie par
   Bigflo). Une seule requête, le serveur vérifie tout et renvoie les erreurs champ par champ.
   Limite : une saisie non envoyée ne suit pas l'étudiant sur un autre téléphone.
2. **Enregistrement de chaque champ dès qu'il est rempli** : rien n'est perdu, mais beaucoup de
   requêtes et un code plus lourd pour des connexions mobiles qui coupent.
3. **Tout garder dans le navigateur jusqu'à l'écran 3** : plus simple, mais le serveur vérifie tard
   et l'écran « Suivi » a besoin du numéro tôt.

## Les champs

| Champ | Obligatoire | Règle | Message d'erreur |
|---|---|---|---|
| Numéro WhatsApp | oui | +225 imposé ; 10 chiffres commençant par 01, 05 ou 07 (mobiles ivoiriens) ; espaces, points et tirets acceptés à la saisie, retirés au serveur ; enregistré sous la forme `+2250700000000` | « Ton numéro doit avoir 10 chiffres et commencer par 01, 05 ou 07. » |
| Type de document | oui | mémoire, rapport de stage, exposé ou projet ; mémoire choisi par défaut | — (toujours un choix) |
| Thème | oui | 3 à 90 caractères ; **vide au départ** (voir plus bas) | « Écris le thème de ta soutenance (3 à 90 caractères). » |
| Durée de la présentation | oui | 10, 15, 20 ou 30 minutes ; 15 par défaut | — |
| Langue des diapos | oui | français ou anglais ; français par défaut | — |
| Ton nom | oui | 2 à 80 caractères | « Écris ton prénom et ton nom. » |
| École ou université | oui | 2 à 120 caractères | « Écris le nom de ton école. » |
| Encadreur | non | 80 caractères au plus | « 80 caractères au maximum. » |
| Logo de l'école | non | PNG ou JPEG, 2 Mo au plus, vérifié par ses vrais octets | « Envoie le logo en PNG ou JPEG, de 2 Mo au maximum. » |

Pour tous les textes : espaces de début et de fin retirés, caractères de contrôle retirés. Le nombre
de caractères du thème s'affiche sous le champ (« 29 / 90 »), comme dans la maquette.

**Thème vide au départ.** La maquette prévoyait un thème « repris du titre de ton document ». La
lecture du document ne repère pas le titre du mémoire, et le deviner donnerait parfois « Dédicace »
ou « Introduction ». Le champ est donc vide, avec l'indication « Le titre de ton mémoire ou de ton
exposé. » À reprendre quand l'analyse saura trouver le titre.

**Logo en SVG refusé.** La maquette acceptait le SVG. Un SVG peut contenir du code, et PowerPoint
l'insère mal depuis python-pptx : on s'en tient au PNG et au JPEG.

## Comment ça marche

**Serveur :**
- `PUT /api/commandes/{code}/informations` reçoit le formulaire (multipart : les champs, plus le
  logo s'il y en a un). Il vérifie tous les champs d'un coup.
  - Tout est bon : il enregistre et répond 200 avec les informations enregistrées.
  - Des champs sont faux : il répond 422 avec `{erreurs: {champ: message}}` et n'enregistre rien.
  - Code inconnu : 404 « Commande introuvable. ».
  - Commande qui n'est pas prête (document refusé, ou lecture pas finie) : 409 avec un message pour
    l'étudiant (« Ton document n'est pas encore prêt. Reviens à l'étape 1. »).
  - Analyse déjà lancée (statut autre que `creee`) : 409 « Ton analyse a commencé : tes
    informations ne peuvent plus changer. » Jusque-là, tout est modifiable, numéro compris.
  - Commande expirée (date d'expiration passée) : 409 « Cette commande a expiré. Recommence en
    envoyant ton document. »
- **Pas de route de lecture** (choix du constructeur) : le formulaire se reprend depuis le brouillon
  du navigateur, qui reste après l'enregistrement. Une route qui rendrait le numéro, le nom et
  l'école à quiconque connaît le code n'apporterait rien aujourd'hui ; la reprise depuis un autre
  téléphone passe par l'écran « Suivi », qui demandera le code **et** le numéro.
- **Le logo** est rangé dans le dossier de la commande (`commandes/<code>/logo.png` ou `.jpg`),
  inscrit dans la table des fichiers (rôle `logo`), effacé à la **date d'expiration de la commande**
  (jamais plus tard que le document lui-même). Enregistrer les informations ne prolonge pas la
  commande. Un nouveau logo
  remplace l'ancien (l'ancien fichier est effacé). Une case « retirer le logo » l'efface. En cas
  d'erreur, aucun fichier ne reste sans ligne en base (même règle qu'à l'étape Envoi).
- **Migration 0003** : colonnes `theme`, `duree` (minutes), `nom_etudiant`, `ecole`, `encadreur`
  dans la commande (`whatsapp`, `type_document` et `langue` existent déjà).

**Site :**
- `site/src/creer/EcranInfos.jsx`, sur la route `/creer/informations` : le formulaire de la
  maquette, avec le même CSS (déjà dans `creer.css`), l'étape 2 en cours dans l'en-tête et la fiche
  « Ta commande » à droite (le type de document s'y affiche une fois choisi).
- **Brouillon** : chaque frappe est gardée dans `sessionStorage`, et le brouillon reste après
  l'enregistrement (c'est lui qui remplit le formulaire au « Retour » depuis l'écran 3). Si
  l'étudiant envoie un autre fichier à l'écran 1, le nouveau formulaire reprend les champs du
  brouillon (numéro, nom, école…) : il n'a pas à tout retaper.
- **Le logo n'est pas gardé dans le brouillon** (un fichier ne se range pas dans `sessionStorage`).
  Après un rafraîchissement avant « Continuer », le champ affiche « Choisis à nouveau ton logo ».
  Une fois enregistré, le serveur le garde : l'écran indique « Logo enregistré » avec « Retirer ».
- Les erreurs du serveur s'affichent sous chaque champ (style `.champ.faux` de la maquette), et la
  page remonte au premier champ en erreur.
- Sans code de commande dans l'onglet (arrivée directe sur `/creer/informations`), l'écran renvoie
  à l'écran 1.
- Hors ligne ou serveur arrêté : le message « Pas de connexion avec le serveur. Vérifie ta
  connexion et réessaie. », le brouillon reste.

## Tests

- **Serveur (pytest) :** enregistrement complet ; chaque règle de champ (numéro court, numéro fixe
  en 27, espaces acceptés, thème trop court, nom vide, encadreur trop long) ; logo PNG accepté,
  faux PNG refusé, logo trop gros refusé, logo remplacé puis retiré sans fichier orphelin ; code
  inconnu ; commande refusée, en lecture, déjà analysée ou expirée → 409 ; logo effacé à
  l'expiration de la commande.
- **Site (Vitest) :** saisie puis « Continuer » → envoi et passage à `/creer/style` ; erreurs du
  serveur affichées sous les bons champs ; brouillon repris après rafraîchissement (logo à
  rechoisir) ; brouillon repris pour une nouvelle commande ; hors ligne ; sans code → retour à
  l'écran 1.
- **Essai réel** dans le navigateur, avec l'API et le travailleur lancés.

## Laissé au constructeur

Le découpage des composants React, le nom exact des colonnes et des clés de brouillon, la forme
exacte du JSON (tant que l'étudiant ne voit que des messages clairs).
