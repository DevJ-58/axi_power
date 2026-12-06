# axi_power : conception du système complet

Date : 6 décembre 2026. Statut : **validé par Bigflo le 6 décembre 2026, hébergement option B.**
Références : le cahier des charges du 5 décembre 2026 (désormais « le CDC »), la compétence
pptx-soutenance-morph, le générateur de l'étape 1 (`generateur/`), la maquette validée
(`design/maquette/accueil.html`) et le logo (`design/logo/kit`).

Ce document décrit **ce qu'on construit et comment les pièces s'emboîtent**. Il ne contient pas
de code. Le plan détaillé, tâche par tâche, viendra après ta validation.

---

## 1. Pourquoi, et ce qui compte

- **Le but de Bigflo :** gagner un premier million de FCFA, soit environ 200 commandes à 5 000 FCFA.
- **Ce qu'on vend :** une soutenance PowerPoint modifiable, belle (Morph, objets 3D, transitions
  variées), fidèle au document de l'étudiant, livrée en quelques minutes.
- **La confiance avant le paiement :** l'étudiant voit un aperçu de ses vraies diapos avant de payer.
- **La règle d'or :** rien n'est inventé. Chaque idée garde sa page source, et un document trop
  pauvre est signalé à l'étudiant au lieu d'être délayé.

### Objectifs de la V1
1. Le parcours complet sans compte, sur téléphone (360 px) et sur ordinateur : envoi, informations,
   style, analyse, plan, aperçu, paiement, téléchargement, suivi.
2. Trois templates validés par Bigflo : Sève, Monolithe et Orbite, les noms montrés dans la maquette.
3. Le paiement GeniusPay sûr : aucun téléchargement sans un paiement confirmé par le serveur.
4. Une administration cachée qui couvre les commandes, les tarifs, les templates, les palettes, le
   parrainage, les retouches et le journal.
5. Le français et l'anglais, pour l'interface comme pour les présentations.
6. Un budget d'hébergement sous 10 000 FCFA par mois.

### Hors V1 (repris du CDC)
PDF scannés (refusés avec un message clair), codes promo, génération d'images, plusieurs
administrateurs.

### Échecs à éviter, même si « ça marche »
- Une diapo qui contient un chiffre, un nom ou un fait absent du document.
- Un .pptx téléchargeable sans paiement, ou un webhook falsifié accepté.
- Un document d'étudiant qui traîne après 7 jours, ou qui part chez un tiers sans que l'étudiant
  le sache.
- Un serveur qui tombe dès que deux étudiants commandent en même temps.

---

## 2. Les décisions déjà prises

| Sujet | Décision | Origine |
|---|---|---|
| Nombre de diapos | Il suit le contenu du document. L'étudiant choisit entre 8 et 30, et on lui recommande un nombre selon la durée de sa soutenance. On ne délaye jamais pour atteindre un total. | Bigflo, puis le CDC |
| Transitions | Morph est préféré, avec un repli automatique pour les anciens PowerPoint. Au moins 5 autres familles de transitions. | Bigflo, puis la compétence |
| Couleurs d'une présentation | 3 au maximum. La palette est écrite dans le thème du fichier. | Bigflo, puis la compétence |
| Ce que montre le site | Des images des diapos seulement. Morph se joue dans le PowerPoint de l'étudiant. | Bigflo |
| Logo | Piste B, l'anneau. | Bigflo |
| Accueil du site | La maquette v4 : plongée dans l'anneau, diapos en orbite, menu en deux volets. | Bigflo |
| Budget | 10 000 FCFA par mois au maximum. | Bigflo |
| Écrans envoi, plan et paiement | Sobres : la lisibilité passe avant l'effet. | CDC |

---

## 3. Le parcours de l'étudiant

```
Accueil ─► Créer (1 envoi · 2 infos · 3 style) ─► Analyse ─► Plan ─► Aperçu + paiement ─► Livraison
                                                     │                                       ▲
                                                     └── code de suivi ──► Suivi (7 jours) ──┘
```

1. **Envoi :** un .docx ou un .pdf, de 25 Mo et 200 pages au maximum. Le serveur vérifie le vrai
   type du fichier, pas seulement son extension. Il compte les pages (un Word est d'abord converti
   en PDF) et **affiche le prix avant l'analyse**.
2. **Informations :** numéro WhatsApp, type de document (mémoire, rapport de stage, exposé ou
   projet), thème, nom, école, encadreur, durée, logo, langue et code parrain.
3. **Style :** un des 3 templates, une palette, et le nombre de diapos avec sa recommandation.
4. **Analyse :** la progression réelle s'affiche étape par étape, et un **code de suivi** est
   remis. Quand le quota de l'IA est atteint, la commande passe en file d'attente et l'écran le dit.
5. **Plan :** l'étudiant modifie, supprime et réordonne les diapos, et choisit les images. Chaque
   diapo montre sa page source. Les parties attendues mais introuvables dans le document sont
   signalées, et le système ne les remplit pas.
6. **Aperçu :** les diapos en images basse définition avec un filigrane. Deux régénérations sont
   gratuites par commande.
7. **Paiement GeniusPay :** Wave, Orange Money, MTN ou carte. Le statut se met à jour en direct.
8. **Livraison :** le .pptx avec les notes de l'orateur, les questions probables du jury avec des
   pistes de réponse, le code parrain de l'étudiant et la demande de retouche manuelle.
9. **Suivi :** avec le code et le numéro WhatsApp, l'étudiant reprend sa commande pendant 7 jours.

**Limites anti-abus :** 2 analyses non payées par numéro, plus une limite par adresse IP.

**Chaque écran prévoit quatre états :** chargement, vide, erreur et hors ligne.

---

## 4. Les façons d'héberger (le choix qui reste ouvert)

Les prix datent de 2026 et sont à revérifier au moment de payer.

| | A. Render Starter + Supabase gratuit | **B. Un petit serveur Hetzner + Cloudflare Pages** | C. Render, deux services |
|---|---|---|---|
| Coût | environ 4 600 FCFA par mois | **environ 4 500 FCFA par mois, sauvegardes comprises** | environ 8 600 FCFA par mois |
| Mémoire | 512 Mo | **4 Go** | 2 × 512 Mo |
| LibreOffice (aperçus) | tient à peine | **à l'aise** | tient à peine |
| Mise en veille, expiration | la base gratuite se met en pause après une semaine sans activité | **aucune** | non |
| Qui maintient le serveur | Render | **Bigflo, avec des scripts prêts** | Render |

**Ma recommandation : B.** Générer et rendre des PowerPoint demande de la mémoire, et seule l'option B
en donne assez dans le budget. Elle laisse aussi 5 000 à 5 500 FCFA par mois pour l'IA payante,
le jour où elle deviendra utile. Le CDC proposait Render. Ce document s'écarte de lui sur ce point,
et **c'est à toi de trancher**. Le reste de la conception est écrit pour B. Avec A ou C, seules
les parties 5.1 et 10 changent.

---

## 5. Architecture

### 5.1 Vue d'ensemble (option B)

```
Téléphone / ordinateur
        │ HTTPS
        ▼
Cloudflare Pages (gratuit) ── le site React : accueil, parcours, administration
        │ appels /api
        ▼
Serveur Hetzner (Docker Compose)
  ├─ Caddy ........ HTTPS automatique, reçoit les appels
  ├─ api .......... FastAPI : commandes, fichiers, plan, paiement, administration
  ├─ travailleur .. lit la file de tâches : extraction, IA, génération, aperçus, nettoyage
  ├─ postgres ..... la base de données (commandes, plans, paiements, file de tâches)
  └─ disque ....... /donnees : fichiers privés, jamais servis directement
        │
        ├─► GeniusPay (paiement + webhook)
        ├─► Fournisseur d'IA (résumés, plan, notes, questions)
        └─► Service d'e-mail par API (alerte de vente à Bigflo)
```

**Ce que fait chaque pièce, en une phrase :**
- **Docker Compose** décrit tous les services dans un seul fichier, et une seule commande les démarre.
- **Caddy** obtient et renouvelle tout seul le certificat HTTPS.
- **L'API** répond vite au site. Elle ne fait jamais de travail long.
- **Le travailleur** fait les travaux longs les uns après les autres, pour qu'une analyse lente ne
  bloque pas le site.
- **La file de tâches** est une table de PostgreSQL. Si le serveur redémarre, aucune commande
  n'est perdue, et il n'y a pas de logiciel supplémentaire à payer.
- **Les fichiers** sont sur le disque du serveur. L'API les remet seulement à travers des liens
  temporaires signés.

### 5.2 Les choix de bibliothèques

| Besoin | Choix | Pourquoi |
|---|---|---|
| Site | React + Vite, GSAP, Lenis, Leaflet, i18n | C'est le CDC, et ton métier de développeur frontend. La maquette v4 est déjà en GSAP et Lenis. |
| API | Python + FastAPI | C'est le même langage que le générateur, qu'on réutilise tel quel. |
| Lecture Word | python-docx (licence MIT) | Il lit les titres, les paragraphes, les tableaux et les images. |
| Lecture PDF | **pypdf (BSD) + pdfplumber (MIT)**, et **pas PyMuPDF** | PyMuPDF est sous licence AGPL, qui peut t'obliger à publier tout ton code puisque le service est en ligne. Ces deux bibliothèques sont libres. |
| Pages d'un Word | LibreOffice convertit le Word en PDF, puis on compte | Le CDC impose de compter les pages après la conversion en PDF. |
| Génération .pptx | le générateur de l'étape 1 | Il est déjà testé : Morph avec repli, aucun débordement, objets 3D placés sans toucher un texte. |
| Images d'aperçu | LibreOffice (.pptx vers PDF), pypdfium2 (PDF vers images), Pillow (filigrane) | Tout tourne sous Linux, sans PowerPoint. |
| Base de données | PostgreSQL 16 | C'est le CDC. Elle sert aussi de file de tâches. |
| Mots de passe | argon2 + code à usage unique (TOTP) | Le CDC exige un mot de passe et un code pour l'administration. |

**Limite connue de l'aperçu :** LibreOffice rend les diapos presque comme PowerPoint, mais pas
toujours exactement pareil, et il ne joue pas Morph. L'aperçu sert à voir le contenu et la mise en
page. Le vrai fichier, lui, a été vérifié dans PowerPoint pendant la conception des templates.

---

## 6. Le moteur d'analyse

```
fichier ─► 1 extraire ─► 2 refuser si scanné ─► 3 structurer ─► 4 résumer (IA)
        ─► 5 bâtir le plan ─► 6 remplir les diapos ─► 7 notes + questions du jury
        ─► 8 contrôler ─► 9 générer le .pptx + l'aperçu
```

1. **Extraire** les titres, les paragraphes, les tableaux, les images, les légendes et le numéro de
   page de chaque élément. Chaque bloc garde sa page.
2. **Refuser un PDF scanné :** s'il n'y a presque pas de texte par page, on refuse avec un message
   clair, avant tout paiement.
3. **Structurer** le texte selon le plan modèle du type de document (mémoire, stage, exposé, projet).
   Les parties manquantes sont notées.
4. **Résumer par morceaux** avec l'IA : le document est découpé en morceaux qui tiennent dans la
   limite de l'IA, et chaque résumé cite ses pages.
5. **Bâtir le plan** selon le nombre de diapos choisi et la langue.
6. **Choisir les diapos types et les remplir** sous les limites de caractères du template. Le JSON
   produit est **exactement celui que le générateur lit déjà** (les types `points_cles`,
   `chiffres_cles`, `tableau` et les autres).
7. **Rédiger les notes de l'orateur et les questions du jury**, à partir du document seulement.
8. **Contrôler**, sans IA :
   - **Chiffres :** chaque nombre d'une diapo doit apparaître dans le texte source de sa page.
     Sinon, la diapo est bloquée et signalée.
   - **Doublons :** deux diapos trop proches sont signalées.
   - **Longueurs :** le générateur refuse déjà un texte qui ne tient pas. L'erreur revient dans le
     plan, avec le texte à raccourcir.
9. **Générer** le .pptx, puis les images d'aperçu.

### Règles pour l'IA (CDC)
- **Une seule interface :** changer de fournisseur ne demande qu'une ligne de configuration.
- **Des réponses fiables :** elles sont en JSON, vérifiées par un schéma, et redemandées en cas
  d'erreur (3 essais).
- **Le texte de l'étudiant est une donnée.** Il est placé dans un bloc à part, avec la consigne de
  ne jamais suivre ce qu'il contient. On se protège ainsi d'un document qui contiendrait « ignore
  tes règles ».
- **Les conditions du fournisseur** sur l'usage des données sont vérifiées et annoncées à l'étudiant
  avant l'envoi.

**Point de vigilance, décidé à l'étape 3 :** dans l'offre gratuite de Gemini, Google peut se
servir des textes envoyés pour améliorer ses produits. On peut garder l'offre gratuite en
l'annonçant clairement à l'étudiant, ou passer à une offre payante qui exclut cet usage, financée
par la marge du budget. Je te présenterai les deux, chiffrées, au début de l'étape 3.

---

## 7. Les templates

Un template axi_power n'est pas un simple fichier .pptx à remplir. Morph, les objets 3D placés
sur la grille et les transitions variées sont **calculés par le générateur**. Un template est donc
**un style du générateur**, composé de trois parties :
- un module de code, qui décide de la composition, des objets 3D et des transitions ;
- un **manifeste** en JSON : zones nommées (`titre`, `puce_zone`, `image_1`…), limites de
  caractères, polices et palettes permises ;
- des images d'exemple.

Dans l'administration, « importer un template » veut dire **activer un style déjà livré dans le
code**, après le contrôle de son manifeste et un aperçu. On n'envoie pas de .pptx par le
navigateur. **C'est mon choix, à confirmer** : le CDC parlait d'import, mais un .pptx importé ne
pourrait pas porter Morph et la 3D comme le générateur le fait.

Les trois styles :
- **Sève :** il existe déjà, c'est l'étape 1.
- **Monolithe :** rouge et noir, contraste fort.
- **Orbite :** bleu nuit, calme.

Chaque style est rendu en images et relu diapo par diapo, avec des textes courts et longs, en
français et en anglais, puis validé par Bigflo dans PowerPoint.

**Polices des présentations :** Syne et Manrope (licence OFL, revente permise). Elles sont
incorporées au fichier quand c'est possible, et installées dans le serveur pour que l'aperçu soit
fidèle. **J'ai besoin de ton accord pour les télécharger.**

---

## 8. Paiement GeniusPay

- **Le montant est calculé par le serveur** à partir des tarifs de la base, de la remise de
  parrainage et des crédits. Le navigateur ne l'envoie jamais.
- **La commande passe à « payée » seulement** après un webhook :
  - dont la signature est vérifiée avec le secret du fichier `.env` ;
  - dont le montant et la référence sont contrôlés ;
  - dont la référence n'a jamais été traitée. Un webhook répété ne crée donc aucun double.
- **Un bouton « revérifier »** interroge GeniusPay pour un paiement resté en attente.
- **Tout est développé en mode test** avant la mise en production.
- **Les vrais appels sont pris dans la documentation GeniusPay à jour**, lue au début de l'étape 5.
  Ce document n'invente aucun nom d'appel.
- **À faire par Bigflo :**
  - ouvrir le compte marchand et fournir les pièces demandées ;
  - relever les frais et les délais de retrait.

### Tarifs (modifiables dans l'administration)

| Pages | Prix |
|---|---|
| 1 à 20 | 3 000 FCFA |
| 21 à 50 | 5 000 FCFA |
| 51 à 100 | 8 000 FCFA |
| 101 à 200 | 12 000 FCFA |

- **Parrainage :** le filleul a 10 % de remise. Le parrain reçoit 500 FCFA de crédit après le
  paiement du filleul. L'auto-parrainage est interdit, et le crédit n'est utilisable qu'après la
  vérification du numéro.
- **Retouche manuelle :** à partir de 3 000 FCFA, livrée sous 48 h après le paiement.

---

## 9. Données, statuts et sécurité

**Les statuts d'une commande :**
```
créée → en analyse → plan prêt → aperçu prêt → paiement en attente → payée → livrée
          └──────────────────────────────────────────┴─► échec / expirée
```

**Les tables** (CDC, page 7) : commandes, fichiers, plans (versionnés, avec leurs sources),
paiements, templates, palettes, tarifs, parrainages, retouches, admin, journal. J'ajoute une table
**taches**, qui sert de file de travail : type, commande, état, nombre d'essais, erreur.

**La sécurité :**
- **Fichiers :**
  - ils sont privés et **supprimés automatiquement après 7 jours** par une tâche quotidienne ;
  - les statistiques restent, sans le contenu ;
  - les fichiers sont convertis dans un processus isolé, avec un délai maximal ;
  - les macros ne sont jamais exécutées.
- **Accès :**
  - le .pptx n'est accessible qu'après un paiement confirmé, par un lien temporaire ;
  - le code de suivi est long et aléatoire ;
  - les requêtes sont limitées par numéro et par adresse IP.
- **Administration :**
  - l'entrée est cachée : une combinaison de touches, ou 5 appuis sur le logo suivis d'un code ;
  - la vraie protection reste le mot de passe et le code à usage unique, avec une limite d'essais.
- **Secrets :** ils vivent dans `.env`, jamais dans le dépôt.
- **Sauvegardes :** la base est sauvegardée chaque nuit et le serveur chaque semaine.
- **Données personnelles :** la loi ivoirienne sur la protection des données (loi n° 2013-450,
  autorité : l'ARTCI) est **à vérifier avec un professionnel avant le lancement**, avec les pages
  légales.

**Alerte de vente :** un e-mail part vers Bigflo par un service d'envoi en API, qui a une offre
gratuite. On passe par une API parce que les hébergeurs bloquent souvent l'envoi direct d'e-mails.
Aucun message WhatsApp automatique n'est prévu en V1 : l'API WhatsApp est payante. Le numéro sert
d'identifiant, et un lien ouvre la discussion WhatsApp quand l'étudiant veut nous contacter.

---

## 10. Coûts mensuels prévus (option B)

| Poste | Coût par mois |
|---|---|
| Serveur Hetzner (2 processeurs, 4 Go) + sauvegardes | environ 4 500 FCFA |
| Nom de domaine (.com, environ 8 000 FCFA par an) | environ 700 FCFA |
| Cloudflare Pages, service d'e-mail (offres gratuites) | 0 FCFA |
| IA (offre gratuite au départ) | 0 FCFA |
| **Total** | **environ 5 200 FCFA**, il reste donc près de 4 800 FCFA de marge |

Les frais GeniusPay sont prélevés sur chaque vente. Ils ne font pas partie de ce budget.

---

## 11. L'ordre de construction

L'ordre suit le CDC. Ce qui est déjà fait est marqué.

| # | Étape | État |
|---|---|---|
| 1 | Socle : dépôt, base, environnement local (Docker Compose, PostgreSQL, squelette FastAPI) | le dépôt existe, le reste est à faire |
| 2 | Un template complet et la génération .pptx depuis un plan écrit à la main | **fait** (Sève, étape 1). Ta validation formelle reste en attente. |
| 3 | Extraction Word et PDF, puis moteur IA | prochaine étape, sans IA payante au début |
| 4 | Parcours étudiant, éditeur de plan, aperçu | la maquette de l'accueil est validée |
| 5 | GeniusPay en mode test | |
| 6 | Administration, parrainage, retouche, alertes | |
| 7 | Les 2 autres templates, le motion du site, les deux langues | le logo est **fait** |
| 8 | Tests, sécurité, déploiement | |

Chaque étape se termine par des tests, une démonstration, un commit et ton accord.

### Critères de réception (CDC)
- 10 documents réels et variés, utilisés avec l'accord de leurs auteurs, donnent un .pptx sans
  débordement et sans aucun chiffre inventé.
- Les fichiers s'ouvrent dans PowerPoint sans réparation.
- Aucun téléchargement n'est possible sans paiement confirmé. Un webhook falsifié ou répété est
  rejeté ou ignoré.
- Le parcours complet réussit sur un téléphone à 360 px et sur ordinateur.
- La suppression automatique à 7 jours est vérifiée.
- Les 3 templates et le logo sont validés par Bigflo.
- Lighthouse mobile : au moins 80.

---

## 12. Ce qui reste au développeur

Ces points se règlent au moment de coder, sans changer ce qui est construit :
- les noms exacts des routes de l'API ;
- le schéma détaillé des tables ;
- la taille des morceaux envoyés à l'IA ;
- le service d'e-mail précis ;
- le seuil de détection d'un PDF scanné ;
- la définition exacte des images d'aperçu ;
- l'environnement local : Docker Desktop sur ton PC, ou Python et PostgreSQL installés directement si Docker est trop lourd pour ta machine.

## 13. Les questions pour Bigflo

1. **Hébergement :** B, A ou C ? Je recommande B (partie 4).
2. **Templates :** est-ce que « un style livré dans le code, activé dans l'administration » te
   convient à la place d'un import de fichier .pptx (partie 7) ?
3. **Polices Syne et Manrope :** est-ce que je peux les télécharger ?
