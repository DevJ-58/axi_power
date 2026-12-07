# Écran d'analyse, morceau 4 (conception)

Validé par Bigflo le 7 décembre 2026. Textes et mise en page : maquette `design/maquette/parcours.html`,
section `e-analyse`.

## Pourquoi
Après « Lancer l'analyse » (écran 3), l'étudiant voit aujourd'hui « en construction ». Il doit suivre
la **progression réelle** de son analyse, garder son **code de suivi**, et savoir quoi faire si son
document est trop court, si l'IA est saturée ou si l'analyse échoue. Rien n'est inventé : l'écran ne
montre que ce que le serveur sait.

## Approches
- **Retenue : le site interroge le serveur toutes les 3 secondes** (une petite route de lecture). Simple,
  marche derrière tous les relais, et le serveur ne garde aucune connexion ouverte.
- Écartées : connexion permanente (WebSocket, SSE) — plus de code et de pannes possibles pour un gain
  invisible à 3 secondes près.

## Ce qui est construit

### 1. Serveur : `GET /api/commandes/{code}/analyse`
Répond `{etat, code, pages, etapes, …}` ; 404 si la commande n'existe pas. `etat` :
- `en_cours` : `etapes` = 5 lignes `{nom, statut: fait|cours|attente, detail}` :
  1. Lecture des N pages (toujours faite) ;
  2. Repérage des parties (« N parties trouvées ») ;
  3. Résumé partie par partie (« 3 sur 6 », jauge) ;
  4. Construction du plan ;
  5. Rédaction des diapos, chaque chiffre contrôlé (« 2 sur 4 », jauge).
  Le moteur écrit son avancement (`avancement` dans `analyse.partiel.json`) à chaque étape ; la route le
  lit, sans relire le document.
- `file` : quota de l'IA atteint (`en_file_depuis`) : `position` dans la file (commandes en file depuis
  plus longtemps, + 1) et `prochain_essai` (heure de la tâche).
- `ecart` : le document permet moins de diapos que demandé : `{demande, possible}`.
- `trop_pauvre` : le document ne permet pas une soutenance sans inventer.
- `echec` : l'analyse a échoué (`refus = 'analyse'`).
- `pret` : commande `plan_pret`.

### 2. Document trop court : arrêt avant l'IA (choix de Bigflo)
Le nombre de diapos possible est connu avant tout appel à l'IA. Si `ecart`, l'analyse **s'arrête
avant le premier appel** et écrit `analyse.json` avec `en_attente: "ecart"`. L'étudiant choisit :
- « Continuer avec N diapos » → `POST /api/commandes/{code}/analyse/continuer` : note l'accord
  (`ecart_accepte`) et relance la tâche `analyser` ; la répartition remplit ce qui est possible ;
- « Envoyer un document complété » → retour à l'écran 1 (nouvelle commande).

### 3. Limite anti-abus
Au lancement (écran 3, `PUT …/style`), le serveur refuse (409) une **3e analyse non payée** pour un même
numéro WhatsApp : commandes non expirées en `en_analyse`, `plan_pret`, `apercu_pret` ou
`paiement_attente`. Message : « Tu as déjà 2 analyses non payées avec ce numéro. Termine l'une d'elles
ou attends qu'elle expire (7 jours). » La limite par adresse IP viendra avec la mise en ligne.

### 4. Site : `EcranAnalyse` sur `/creer/analyse`
- Titre « On lit ton document », chapo « Compte quelques minutes. Tu peux fermer cette page : ton code
  te ramène ici. », grand code avec « Copier le code », liste des 5 étapes (`aria-live="polite"`).
- « Voir mon plan » actif seulement à `pret` ; il mène à `/creer/plan` (écran Plan : morceau suivant,
  « en construction » pour l'instant).
- États `file`, `ecart`, `trop_pauvre`, `echec` avec les textes de la maquette ; hors ligne : message et
  nouvel essai automatique ; commande introuvable : retour à l'écran 1.
- Étape 4 « Plan » allumée dans l'en-tête.

## Non-objectifs
L'écran Plan ; l'écran Suivi (reprise avec code + WhatsApp) ; la limite par adresse IP ; l'envoi d'un
message WhatsApp en fin d'analyse.

## Échecs à éviter
Une progression inventée (jauge qui avance sans travail réel) ; un appel à l'IA dépensé avant que
l'étudiant ait choisi pour un document trop court ; une analyse bloquée sans message ; le chemin d'un
fichier ou le texte du document renvoyé par la route.
