# Écran Suivi : retrouver sa commande

**Pourquoi.** Le code de suivi n'était gardé que dans l'onglet : en le fermant, l'étudiant perdait sa
commande (par exemple pendant l'attente de l'IA). Le lien « Suivre ma commande » était caché dans le menu.

**Ce qui est fait.**
- Écran `/creer#suivi` : code de suivi + numéro WhatsApp, bouton « Retrouver ma commande ».
- Liens visibles : en-tête de l'accueil, et en-tête de la création (« Ma commande » sur téléphone).
- `POST /api/suivi {code, whatsapp}` → `{code, ecran}` ; écran selon le statut : `creee` → style,
  `en_analyse` et `echec` → analyse, `plan_pret` → plan, ensuite → apercu.
- Code tapé librement (minuscules, espaces, tirets) ; numéro lu comme à l'écran 2.
- Tout refus (mauvais code, mauvais numéro, commande expirée ou sans numéro) : 404 et le même message,
  « Code ou numéro incorrect, ou commande de plus de 7 jours. », pour ne rien laisser deviner.

**Approches écartées.** Code seul (quelqu'un qui voit le code ouvrirait la commande) ; garder le code
dans localStorage (ne marche pas d'un téléphone à un autre, et laisse la commande sur un appareil partagé).

**Laissé pour plus tard.** Limite d'essais par adresse IP ; une commande déposée sans écran 2 n'a pas de
numéro et ne peut pas être retrouvée.
