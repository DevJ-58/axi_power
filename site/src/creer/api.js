// Appels au serveur pour l'envoi du document. Le navigateur ne calcule jamais le prix : il l'affiche.

export const MESSAGE_HORS_LIGNE = 'Pas de connexion avec le serveur. Vérifie ta connexion et réessaie.'
export const MESSAGE_SERVEUR = "Le serveur n'a pas pu traiter ta demande. Réessaie dans quelques minutes, ou écris-nous sur WhatsApp."

/** Le serveur refuse le fichier (trop gros, mauvais type…) : `message` est à montrer tel quel. */
export class ErreurEnvoi extends Error {
  constructor(raison, message) { super(message); this.raison = raison }
}
/** Le serveur ne répond pas (pas de réseau, serveur arrêté). */
export class HorsLigne extends Error {
  constructor() { super(MESSAGE_HORS_LIGNE) }
}
/** Le code de commande n'existe pas ou plus (expiré, effacé). */
export class CommandeIntrouvable extends Error {}

// 502, 503, 504 : le relais (Vite en développement, Caddy en ligne) répond, mais FastAPI est arrêté.
const SERVEUR_ARRETE = new Set([502, 503, 504])

async function appeler(url, options) {
  let reponse
  try {
    reponse = await fetch(url, options)
  } catch {
    throw new HorsLigne()
  }
  if (SERVEUR_ARRETE.has(reponse.status)) throw new HorsLigne()
  return reponse
}

async function erreurDe(reponse) {
  const corps = await reponse.json().catch(() => ({}))
  return new ErreurEnvoi(corps.raison ?? 'serveur', corps.raison ? corps.message : MESSAGE_SERVEUR)
}

export const TAILLE_MAX = 25 * 1024 * 1024 // la même limite que le serveur (extraction/verifier.py)

/** Message de taille, identique à celui du serveur (extraction/refus.py). */
export const messageTaille = octets => `Ton fichier fait ${Math.ceil(octets / (1024 * 1024))} Mo : la limite est de 25 Mo. `
  + 'Compresse les images dans Word (Fichier, Compresser les images) ou enregistre un PDF plus léger.'

/** Envoie le fichier ; renvoie { code } de la commande créée. */
export async function envoyerDocument(fichier) {
  const corps = new FormData()
  corps.append('fichier', fichier)
  const reponse = await appeler('/api/commandes', { method: 'POST', body: corps })
  if (reponse.status === 201) return reponse.json()
  throw await erreurDe(reponse)
}

/** Où en est la lecture : { etat: lecture | pret | refuse | echec, nom_fichier, taille, … }. */
export async function lireEnvoi(code) {
  const reponse = await appeler(`/api/commandes/${encodeURIComponent(code)}/envoi`, { headers: { Accept: 'application/json' } })
  if (reponse.status === 404) throw new CommandeIntrouvable()
  if (!reponse.ok) throw await erreurDe(reponse)
  return reponse.json()
}

/** Des champs du formulaire sont faux : { champ: message }. */
export class ErreursChamps extends Error {
  constructor(erreurs) { super('Champs à corriger'); this.erreurs = erreurs }
}
/** La commande ne peut plus être modifiée (analyse lancée, expirée…) : `message` est pour l'étudiant. */
export class CommandeFermee extends Error {}

/** Enregistre les informations de l'écran 2 ; renvoie { enregistre, logo }. */
export async function enregistrerInformations(code, champs, logo, retirerLogo) {
  const corps = new FormData()
  Object.entries(champs).forEach(([nom, valeur]) => corps.append(nom, valeur ?? ''))
  if (logo) corps.append('logo', logo)
  else if (retirerLogo) corps.append('retirer_logo', 'true')
  const reponse = await appeler(`/api/commandes/${encodeURIComponent(code)}/informations`, { method: 'PUT', body: corps })
  if (reponse.ok) return reponse.json()
  const contenu = await reponse.json().catch(() => ({}))
  if ((reponse.status === 422 || reponse.status === 413) && contenu.erreurs) throw new ErreursChamps(contenu.erreurs)
  if (reponse.status === 409 && contenu.message) throw new CommandeFermee(contenu.message)
  if (reponse.status === 404) throw new CommandeIntrouvable()
  throw new ErreurEnvoi('serveur', MESSAGE_SERVEUR)
}

// Écran 3 : le template, la palette (son nom seulement) et le nombre de diapos.
export async function enregistrerStyle(code, choix) {
  const reponse = await appeler(`/api/commandes/${encodeURIComponent(code)}/style`, {
    method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(choix),
  })
  if (reponse.ok) return reponse.json()
  const contenu = await reponse.json().catch(() => ({}))
  if (reponse.status === 422 && contenu.erreurs) throw new ErreursChamps(contenu.erreurs)
  if (reponse.status === 409 && contenu.message) throw new CommandeFermee(contenu.message)
  if (reponse.status === 404) throw new CommandeIntrouvable()
  throw new ErreurEnvoi('serveur', MESSAGE_SERVEUR)
}

// Écran 4 : où en est l'analyse ({ etat: en_cours | file | ecart | trop_pauvre | sans_titres | echec | pret | non_lancee, … }).
export async function lireAnalyse(code) {
  const reponse = await appeler(`/api/commandes/${encodeURIComponent(code)}/analyse`, { headers: { Accept: 'application/json' } })
  if (reponse.status === 404) throw new CommandeIntrouvable()
  if (!reponse.ok) throw await erreurDe(reponse)
  return reponse.json()
}

// Document trop court : l'étudiant accepte le nombre de diapos possible, l'analyse reprend.
export async function continuerAnalyse(code) {
  const reponse = await appeler(`/api/commandes/${encodeURIComponent(code)}/analyse/continuer`, { method: 'POST' })
  if (reponse.ok) return reponse.json()
  const contenu = await reponse.json().catch(() => ({}))
  if (reponse.status === 404) throw new CommandeIntrouvable()
  if (reponse.status === 409 && contenu.message) throw new CommandeFermee(contenu.message)
  throw new ErreurEnvoi('serveur', MESSAGE_SERVEUR)
}

// Document trop court : l'étudiant renvoie un document complété ; cette commande est close.
export async function abandonnerAnalyse(code) {
  const reponse = await appeler(`/api/commandes/${encodeURIComponent(code)}/analyse/abandonner`, { method: 'POST' })
  if (!reponse.ok && reponse.status !== 409 && reponse.status !== 404) throw new ErreurEnvoi('serveur', MESSAGE_SERVEUR)
}

// Écran 5 « Vérifie ton plan ». Chaque écriture renvoie le plan à jour ; 422 → erreurs par champ,
// 409 → message (plan changé ailleurs, validé, dernière diapo…), 404 → commande ou diapo introuvable.
const enc = encodeURIComponent

async function lirePlanOu(reponse) {
  if (reponse.ok) return reponse.json()
  const contenu = await reponse.json().catch(() => ({}))
  if (reponse.status === 422 && contenu.erreurs) throw new ErreursChamps(contenu.erreurs)
  if (reponse.status === 409 && contenu.message) throw new CommandeFermee(contenu.message)
  if (reponse.status === 404) throw new CommandeIntrouvable()
  throw new ErreurEnvoi('serveur', MESSAGE_SERVEUR)
}

async function ecrirePlan(code, suite, methode, corps) {
  const options = { method: methode, headers: { 'Content-Type': 'application/json' } }
  if (corps !== undefined) options.body = JSON.stringify(corps)
  return lirePlanOu(await appeler(`/api/commandes/${enc(code)}/plan${suite}`, options))
}

export async function lireFormes() {
  const reponse = await appeler('/api/formes', { headers: { Accept: 'application/json' } })
  if (!reponse.ok) throw new ErreurEnvoi('serveur', MESSAGE_SERVEUR)
  return reponse.json()
}

export async function lirePlan(code) {
  return lirePlanOu(await appeler(`/api/commandes/${enc(code)}/plan`, { headers: { Accept: 'application/json' } }))
}

export const enregistrerDiapo = (code, id, version, diapo) => ecrirePlan(code, `/diapos/${enc(id)}`, 'PUT', { version, diapo })
export const supprimerDiapo = (code, id, version) => ecrirePlan(code, `/diapos/${enc(id)}?version=${version}`, 'DELETE')
export const ordonnerPlan = (code, version, parties) => ecrirePlan(code, '/ordre', 'PUT', { version, parties })
export const enregistrerPartie = (code, k, version, champs) => ecrirePlan(code, `/parties/${k}`, 'PUT', { version, ...champs })
export const enregistrerConclusion = (code, version, conclusion) => ecrirePlan(code, '/conclusion', 'PUT', { version, conclusion })
export const enregistrerNotesFixes = (code, version, notes) => ecrirePlan(code, '/notes-fixes', 'PUT', { version, notes_fixes: notes })
export const revenirPlan = (code, version) => ecrirePlan(code, '/revenir', 'POST', { version })
export const validerPlan = (code, version) => ecrirePlan(code, '/valider', 'POST', { version })
export const rouvrirPlan = code => ecrirePlan(code, '/rouvrir', 'POST')
export const urlImage = (code, nom) => `/api/commandes/${enc(code)}/images/${enc(nom)}`

/** Écran Suivi : { code, ecran } où reprendre ; sinon CommandeIntrouvable avec le message du serveur. */
export async function retrouverCommande(code, whatsapp) {
  const reponse = await appeler('/api/suivi', {
    method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify({ code, whatsapp }),
  })
  if (reponse.status === 404) {
    const corps = await reponse.json().catch(() => ({}))
    throw new CommandeIntrouvable(corps.message ?? 'Code ou numéro incorrect, ou commande de plus de 7 jours.')
  }
  if (!reponse.ok) throw await erreurDe(reponse)
  return reponse.json()
}

// Écran 6 « Ton aperçu » : état de la fabrication ; les trois boutons renvoient l'état à jour.
async function lireApercuOu(reponse) {
  if (reponse.ok) return reponse.json()
  const contenu = await reponse.json().catch(() => ({}))
  if (reponse.status === 404) throw new CommandeIntrouvable()
  if (reponse.status === 409 && contenu.message) throw new CommandeFermee(contenu.message)
  throw new ErreurEnvoi('serveur', MESSAGE_SERVEUR)
}
const actionApercu = suite => async code =>
  lireApercuOu(await appeler(`/api/commandes/${enc(code)}/apercu/${suite}`, { method: 'POST' }))

export const lireApercu = async code =>
  lireApercuOu(await appeler(`/api/commandes/${enc(code)}/apercu`, { headers: { Accept: 'application/json' } }))
export const autreVersion = actionApercu('autre-version')
export const modifierPlan = actionApercu('modifier')
export const reessayerApercu = actionApercu('reessayer')
