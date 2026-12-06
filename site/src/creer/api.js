// Appels au serveur pour l'envoi du document. Le navigateur ne calcule jamais le prix : il l'affiche.

export const MESSAGE_HORS_LIGNE = 'Pas de connexion avec le serveur. Vérifie ta connexion et réessaie.'
const MESSAGE_SERVEUR = "Le serveur n'a pas pu traiter ta demande. Réessaie dans quelques minutes, ou écris-nous sur WhatsApp."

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
