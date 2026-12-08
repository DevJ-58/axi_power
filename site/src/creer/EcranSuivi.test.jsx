import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import App from '../App.jsx'

const CODE = 'AXI-2345-6789-ABCD'
const reponse = (status, corps) => Promise.resolve({ ok: status < 300, status, json: async () => corps })

function serveur(suivi) {
  const fetch = vi.fn((url) => {
    if (url === '/api/suivi') return suivi
    if (url.endsWith('/plan')) return reponse(200, { version: 1, valide: true, nb_diapos: 0, parties: [], alertes: [],
      conclusion: { phrase: '', bilan: [], perspectives: [] }, notes_fixes: { couverture: '', sommaire: '', intercalaires: [] },
      fixes: {} })
    if (url === '/api/formes') return reponse(200, { communs: [{ cle: 'titre' }, { cle: 'notes' }], formes: {}, limites: {} })
    return new Promise(() => {})
  })
  vi.stubGlobal('fetch', fetch)
  return fetch
}

const ouvrir = () => render(<MemoryRouter initialEntries={['/creer#suivi']}><App /></MemoryRouter>)
const remplir = (code = 'axi 2345 6789 abcd', wa = '07 00 00 00 00') => {
  fireEvent.change(screen.getByLabelText('Code de suivi'), { target: { value: code } })
  fireEvent.change(screen.getByLabelText('Numéro WhatsApp'), { target: { value: wa } })
  fireEvent.click(screen.getByRole('button', { name: 'Retrouver ma commande' }))
}

afterEach(() => { vi.unstubAllGlobals(); sessionStorage.clear() })

test('un lien visible de l’accueil mène à l’écran Suivi', () => {
  serveur(reponse(404, {}))
  render(<MemoryRouter initialEntries={['/']}><App /></MemoryRouter>)
  fireEvent.click(screen.getByRole('link', { name: 'Retrouver ma commande' }))
  expect(screen.getByRole('heading', { name: 'Retrouver ma commande' })).toBeInTheDocument()
})

test('l’en-tête de la création a un lien vers le Suivi', () => {
  serveur(reponse(404, {}))
  render(<MemoryRouter initialEntries={['/creer']}><App /></MemoryRouter>)
  fireEvent.click(screen.getByRole('link', { name: 'Retrouver ma commande' }))
  expect(screen.getByRole('heading', { name: 'Retrouver ma commande' })).toBeInTheDocument()
})

test('code et numéro justes : reprise à la bonne étape', async () => {
  const fetch = serveur(reponse(200, { code: CODE, ecran: 'plan' }))
  ouvrir()
  remplir()
  expect(await screen.findByRole('heading', { name: 'Vérifie ton plan' })).toBeInTheDocument()
  expect(sessionStorage.getItem('axi_commande')).toBe(CODE)
  const [, options] = fetch.mock.calls.find(([u]) => u === '/api/suivi')
  expect(JSON.parse(options.body)).toEqual({ code: 'axi 2345 6789 abcd', whatsapp: '07 00 00 00 00' })
})

test('refus : le message du serveur, sans quitter l’écran', async () => {
  serveur(reponse(404, { message: 'Code ou numéro incorrect, ou commande de plus de 7 jours.' }))
  ouvrir()
  remplir()
  expect(await screen.findByText('Code ou numéro incorrect, ou commande de plus de 7 jours.')).toBeInTheDocument()
  expect(screen.getByRole('heading', { name: 'Retrouver ma commande' })).toBeInTheDocument()
  expect(sessionStorage.getItem('axi_commande')).toBeNull()
})

test('champs vides : rien n’est envoyé', () => {
  const fetch = serveur(reponse(404, {}))
  ouvrir()
  remplir('', '')
  expect(screen.getByText('Écris ton code de suivi et ton numéro WhatsApp.')).toBeInTheDocument()
  expect(fetch.mock.calls.some(([u]) => u === '/api/suivi')).toBe(false)
})

test('serveur arrêté : message de connexion', async () => {
  serveur(Promise.reject(new TypeError('réseau')))
  ouvrir()
  remplir()
  expect(await screen.findByText(/Pas de connexion avec le serveur/)).toBeInTheDocument()
})
