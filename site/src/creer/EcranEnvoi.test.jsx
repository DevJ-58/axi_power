import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import App from '../App.jsx'

const CODE = 'AXI-2345-6789-ABCD'
const TARIFS = [
  { pages_min: 1, pages_max: 20, prix: 3000 }, { pages_min: 21, pages_max: 50, prix: 5000 },
  { pages_min: 51, pages_max: 100, prix: 8000 }, { pages_min: 101, pages_max: 200, prix: 12000 },
]
const LECTURE = { etat: 'lecture', nom_fichier: 'memoire.pdf', taille: 2202009 }
const PRET = { ...LECTURE, etat: 'pret', pages: 34, prix: 5000, tarifs: TARIFS }
const SCANNE = "Ce PDF est une suite de photos de pages : on ne peut pas lire son texte sans l'inventer."

const reponse = (status, corps) => Promise.resolve({ ok: status < 300, status, json: async () => corps })

// Simule le serveur : le POST renvoie `envoi`, chaque GET prend l'état suivant de `etats` (le dernier se répète).
function serveur({ envoi = reponse(201, { code: CODE }), etats = [LECTURE] } = {}) {
  const fetch = vi.fn((url, options) => {
    if (options?.method === 'POST') return envoi
    return reponse(200, etats.length > 1 ? etats.shift() : etats[0])
  })
  vi.stubGlobal('fetch', fetch)
  return fetch
}

function ouvrir() {
  render(<MemoryRouter initialEntries={['/creer']}><App /></MemoryRouter>)
}

function deposer(nom = 'memoire.pdf') {
  const fichier = new File(['%PDF-1.4'], nom, { type: 'application/pdf' })
  fireEvent.change(screen.getByLabelText(/Choisir un fichier Word ou PDF/), { target: { files: [fichier] } })
}

const gets = fetch => fetch.mock.calls.filter(([, o]) => o?.method !== 'POST').length

beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }))
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); sessionStorage.clear() })

test('dépôt → lecture → prix', async () => {
  const fetch = serveur({ etats: [LECTURE, PRET] })
  ouvrir()
  expect(screen.getByRole('button', { name: 'Continuer' })).toBeDisabled()
  deposer()
  expect(await screen.findByText('Lecture du fichier…')).toBeInTheDocument()
  expect(fetch).toHaveBeenCalledWith('/api/commandes', expect.objectContaining({ method: 'POST' }))
  expect(sessionStorage.getItem('axi_commande')).toBe(CODE)
  await vi.advanceTimersByTimeAsync(1500)
  const ligne = (await screen.findByText(/21 à 50 pages, ton document/)).closest('tr')
  expect(ligne).toHaveClass('ici')
  expect(ligne).toHaveTextContent(/5\s000 FCFA/)
  expect(screen.getByText(/34 pages, 2,1 Mo/)).toBeInTheDocument()
  const continuer = screen.getByRole('button', { name: 'Continuer' })
  expect(continuer).toBeEnabled()
  fireEvent.click(continuer)
  expect(await screen.findByRole('heading', { name: 'Toi et ta soutenance' })).toBeInTheDocument()
})

test('refus du serveur', async () => {
  const message = "Ce fichier n'est ni un Word (.docx) ni un PDF. Envoie ton document dans l'un de ces deux formats."
  serveur({ envoi: reponse(422, { raison: 'type', message }) })
  ouvrir()
  deposer('photo.pdf')
  expect(await screen.findByRole('alert')).toHaveTextContent(message)
  expect(sessionStorage.getItem('axi_commande')).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: 'Envoyer un autre fichier' }))
  expect(screen.getByText('Dépose ton mémoire ici')).toBeInTheDocument()
})

test('PDF scanné refusé à la lecture', async () => {
  serveur({ etats: [{ ...LECTURE, etat: 'refuse', raison: 'scanne', message: SCANNE }] })
  ouvrir()
  deposer('scan.pdf')
  expect(await screen.findByRole('alert')).toHaveTextContent('photos de pages')
  expect(screen.getByRole('button', { name: 'Continuer' })).toBeDisabled()
})

test('serveur injoignable', async () => {
  vi.stubGlobal('fetch', vi.fn(() => Promise.reject(new TypeError('Failed to fetch'))))
  ouvrir()
  deposer()
  expect(await screen.findByRole('alert')).toHaveTextContent('Pas de connexion avec le serveur. Vérifie ta connexion et réessaie.')
})

test('reprise après rafraîchissement', async () => {
  sessionStorage.setItem('axi_commande', CODE)
  const fetch = serveur({ etats: [PRET] })
  ouvrir()
  expect(await screen.findByText(/34 pages, 2,1 Mo/)).toBeInTheDocument()
  expect(fetch).toHaveBeenCalledWith(`/api/commandes/${CODE}/envoi`, expect.anything())
  expect(fetch.mock.calls.some(([, o]) => o?.method === 'POST')).toBe(false)
})

test('lecture trop longue', async () => {
  const fetch = serveur({ etats: [LECTURE] })
  ouvrir()
  deposer()
  await screen.findByText('Lecture du fichier…')
  await vi.advanceTimersByTimeAsync(3 * 60 * 1000 + 1500)
  expect(await screen.findByRole('alert')).toHaveTextContent('La lecture prend plus de temps que prévu. Réessaie dans quelques minutes.')
  const avant = gets(fetch)
  await vi.advanceTimersByTimeAsync(15000)
  expect(gets(fetch)).toBe(avant)
})

test('code inconnu ou expiré : retour au dépôt', async () => {
  sessionStorage.setItem('axi_commande', CODE)
  vi.stubGlobal('fetch', vi.fn(() => reponse(404, { message: 'Commande introuvable.' })))
  ouvrir()
  expect(await screen.findByText('Dépose ton mémoire ici')).toBeInTheDocument()
  expect(sessionStorage.getItem('axi_commande')).toBeNull()
})

test('serveur arrêté derrière le relais (502) : message hors ligne', async () => {
  sessionStorage.setItem('axi_commande', CODE)
  vi.stubGlobal('fetch', vi.fn(() => Promise.resolve({ ok: false, status: 502, json: async () => { throw new SyntaxError('vide') } })))
  ouvrir()
  expect(await screen.findByRole('alert')).toHaveTextContent('Pas de connexion avec le serveur. Vérifie ta connexion et réessaie.')
  expect(screen.getByRole('button', { name: 'Réessayer' })).toBeInTheDocument()
})

test('fichier de plus de 25 Mo : refusé sans rien envoyer', async () => {
  const fetch = serveur()
  ouvrir()
  const gros = new File(['x'], 'gros.pdf', { type: 'application/pdf' })
  Object.defineProperty(gros, 'size', { value: 300 * 1024 * 1024 })
  fireEvent.change(screen.getByLabelText(/Choisir un fichier Word ou PDF/), { target: { files: [gros] } })
  expect(await screen.findByRole('alert')).toHaveTextContent('Ton fichier fait 300 Mo : la limite est de 25 Mo.')
  expect(fetch).not.toHaveBeenCalled()
})

test('réponse inattendue du serveur : jamais de message technique', async () => {
  sessionStorage.setItem('axi_commande', CODE)
  vi.stubGlobal('fetch', vi.fn(() => Promise.resolve({ ok: true, status: 200, json: async () => { throw new SyntaxError("Unexpected token '<'") } })))
  ouvrir()
  const alerte = await screen.findByRole('alert')
  expect(alerte).toHaveTextContent("Le serveur n'a pas pu traiter ta demande.")
  expect(alerte).not.toHaveTextContent('Unexpected')
})
