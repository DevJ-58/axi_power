# Étape « Envoi » : le site React et le premier écran branché

**Statut :** à valider par Bigflo.
**Conception mère :** `2026-12-06-systeme-axi-power-design.md` (parties 3, 5 et 9).

## Pourquoi

Aujourd'hui, l'accueil et le parcours sont des pages HTML de démonstration : rien n'est envoyé au
serveur. Cette étape pose le **vrai site React** et branche le **premier écran** : l'étudiant
dépose son document, le serveur le lit et lui affiche ses pages et son prix, ou lui dit pourquoi
le fichier est refusé.

**Réussite :** sur ton PC, tu ouvres le site, tu cliques sur « Envoyer mon document », tu déposes
un vrai mémoire, et tu vois son vrai nombre de pages et son vrai prix. Un PDF scanné affiche le
message de refus prévu.

## Ce qui est dans l'étape, et ce qui n'y est pas

**Dedans :**
- l'application React + Vite dans `site/`, avec deux pages : l'accueil (`/`) et la création
  (`/creer`) ;
- l'accueil repris **à l'identique** de la maquette v4 (mêmes textes, styles et animations GSAP) ;
- l'écran 1 « Ton document » avec ses quatre états : vide, lecture, prêt (pages et prix), refus,
  plus le cas « serveur injoignable » ;
- côté serveur : la réception du fichier, la tâche de lecture dans le travailleur, et la question
  « où en est mon envoi ? ».

**Pas dedans (étapes suivantes) :** les écrans 2 à 8, le numéro WhatsApp, l'analyse par l'IA, le
paiement, la mise en ligne. Après l'écran 1, « Continuer » mène à une page « Étape suivante en
construction », visible seulement pendant le développement.

**À ne pas rater (échecs même si « ça marche ») :** un fichier d'étudiant visible par quelqu'un
d'autre ; un prix calculé par le navigateur ; un envoi qui bloque le serveur pendant la
conversion d'un Word ; un message technique montré à l'étudiant.

## Approches considérées

- **A. Vraie appli React maintenant** (choisie par Bigflo) : tout le code écrit est gardé ; l'appli
  est un peu plus longue à monter.
- **B. Brancher la page HTML** : plus rapide à voir, mais le branchement serait réécrit en React.

## Comment ça marche

```
Navigateur                 API (FastAPI)                         Travailleur
──────────                 ─────────────                         ───────────
dépose le fichier ──POST /api/commandes──► vérifie type et taille
                                          enregistre le fichier (privé)
                                          crée la commande + la tâche « lire_document »
                  ◄── 201 { code } ───────
toutes les 1,5 s ──GET /api/commandes/{code}/envoi──►  lit l'état     lit le document (extraction)
                  ◄── { etat: lecture | pret | refuse, pages, prix, message } ─  compte les pages
                                                                     calcule le prix (table tarifs)
```

**Serveur :**
- `POST /api/commandes` reçoit le fichier (multipart). Il refuse tout de suite, sans rien
  enregistrer, un fichier de plus de 25 Mo ou qui n'est ni un .docx ni un .pdf (vrais octets, pas
  l'extension), avec le message prévu pour l'étudiant. Sinon, il range le fichier dans
  `DOSSIER_DONNEES/commandes/<code>/`, crée la commande (statut `creee`), la ligne `fichiers`
  (suppression dans 7 jours) et la tâche `lire_document`. Il ne fait jamais la lecture lui-même.
- La tâche `lire_document` appelle `extraction.extraire`, écrit le résultat en JSON à côté du
  fichier, puis enregistre les pages et le prix calculé avec les tarifs de la base. Si le fichier
  est refusé, elle enregistre la raison ; si la conversion est impossible, la tâche est retentée
  (3 essais, comme toute tâche).
- `GET /api/commandes/{code}/envoi` renvoie `lecture`, `pret` (nom du fichier, taille, pages, prix,
  tarifs) ou `refuse` (message pour l'étudiant). Il ne renvoie jamais le contenu du document.
- Une migration `0002` permet une commande sans numéro WhatsApp, sans type et sans langue (ils
  arrivent à l'écran 2), et ajoute le nom du fichier, sa taille et la raison d'un refus.

**Site :**
- `site/` : React + Vite, en **JavaScript** (pas TypeScript, pour garder peu de fichiers ; tu
  pourras passer en TypeScript plus tard). React Router pour les deux pages. GSAP et Lenis
  installés par npm au lieu d'un lien vers un CDN.
- Pendant le développement, Vite renvoie les appels `/api` vers FastAPI (port 8000) : un seul
  domaine, pas de réglage CORS.
- L'écran d'envoi garde le code de la commande dans le navigateur (`sessionStorage`) pour qu'un
  rafraîchissement de la page ne perde pas l'envoi.

## Choix que j'ai faits (à corriger si besoin)

- **La commande naît à l'envoi du fichier**, avant le numéro WhatsApp, pour afficher le prix tout
  de suite.
- **Le code de suivi** a la forme `AXI-XXXX-XXXX-XXXX` (12 caractères aléatoires, sans lettres
  ambiguës comme O et 0) : assez long pour ne pas être deviné.
- **L'écran interroge le serveur toutes les 1,5 s** pendant la lecture, et s'arrête après
  3 minutes avec un message « ça prend plus de temps que prévu, réessaie ».
- **Pas encore de limite par adresse IP** sur l'envoi : elle est prévue à l'étape sécurité (8).
  Les fichiers restent de toute façon supprimés après 7 jours.

## Tests

- **Serveur (pytest, schéma `tests`) :** envoi accepté, trop gros, mauvais type ; tâche de lecture
  qui donne pages et prix ; PDF scanné refusé avec son message ; code inconnu (404) ; aucune fuite
  du contenu ni du chemin du fichier.
- **Site (Vitest + Testing Library) :** les états de l'écran d'envoi avec un serveur simulé.
- **Essai réel :** les deux documents de `documents_etudiants/` envoyés par le vrai site, dans le
  navigateur, avec FastAPI et le travailleur lancés.

## Laissé au constructeur

Le découpage exact des composants React, les noms des fichiers CSS, le format des réponses
d'erreur de l'API (tant que l'étudiant ne voit qu'un message clair).
