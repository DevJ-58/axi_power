import { act, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, useLocation } from 'react-router-dom'
import App from '../App.jsx'

const CODE = 'AXI-2345-6789-ABCD'
const reponse = (status, corps) => Promise.resolve({ ok: status < 300, status, json: async () => corps })
const ETAPES = [
  { nom: 'Construction des diapos', statut: 'fait' },
  { nom: 'Conversion', statut: 'fait' },
  { nom: 'Images', statut: 'cours' },
]
const base = { code: CODE, regenerations: 0, regenerations_max: 2, etapes: [], fait: 0, total: 0, images: [], diapo: null, message: null }
const EN_COURS = { ...base, etat: 'en_cours', etapes: ETAPES, fait: 12, total: 28 }
const images = n => Array.from({ length: n }, (_, i) => ({ n: i + 1, url: `/api/commandes/${CODE}/apercu/${i + 1}.jpg` }))
const PRET = { ...base, etat: 'pret', images: images(3), total: 3 }

// Simule le serveur : chaque GET renvoie la réponse suivante (la dernière ensuite) ; les POST répondent `post`.
function serveur(etats, post = () => reponse(200, EN_COURS)) {
  const fetch = vi.fn((url, options) => {
    if (options?.method === 'POST') return post(url)
    if (url.includes('/plan')) return new Promise(() => {})  // l'écran Plan reste en chargement
    const etat = etats.length > 1 ? etats.shift() : etats[0]
    return reponse(200, etat)
  })
  vi.stubGlobal('fetch', fetch)
  return fetch
}

function Adresse() {
  const { pathname, search } = useLocation()
  return <output data-testid="adresse">{pathname + search}</output>
}
const ouvrir = () => render(<MemoryRouter initialEntries={['/creer/apercu']}><App /><Adresse /></MemoryRouter>)
const bouton = nom => screen.getByRole('button', { name: nom })
const posts = fetch => fetch.mock.calls.filter(([, o]) => o?.method === 'POST').map(([u]) => u)

beforeEach(() => sessionStorage.setItem('axi_commande', CODE))
afterEach(() => { vi.unstubAllGlobals(); vi.useRealTimers(); sessionStorage.clear() })

test('progression puis vignettes, interrogation toutes les 3 s, aucun POST', async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  const fetch = serveur([EN_COURS, PRET])
  ouvrir()
  expect(await screen.findByText('Images 12 / 28')).toBeInTheDocument()
  expect(screen.getByText('Images 12 / 28').closest('[role="status"]')).not.toBeNull()
  await act(async () => { await vi.advanceTimersByTimeAsync(3000) })
  expect(await screen.findByAltText('Diapo 1')).toHaveAttribute('loading', 'lazy')
  expect(screen.getAllByRole('img', { name: /Diapo/ })).toHaveLength(3)
  await act(async () => { await vi.advanceTimersByTimeAsync(9000) })
  expect(fetch).toHaveBeenCalledTimes(2)  // prêt : plus rien ne bouge
  expect(posts(fetch)).toEqual([])
})

test('une vignette ouvre la diapo en grand ; flèches et Échap', async () => {
  serveur([PRET])
  ouvrir()
  fireEvent.click(await screen.findByRole('button', { name: 'Agrandir la diapo 2' }))
  const dialogue = screen.getByRole('dialog')
  expect(dialogue).toHaveTextContent('2 / 3')
  fireEvent.keyDown(dialogue, { key: 'ArrowRight' })
  expect(dialogue).toHaveTextContent('3 / 3')
  fireEvent.keyDown(dialogue, { key: 'ArrowLeft' })
  fireEvent.keyDown(dialogue, { key: 'ArrowLeft' })
  expect(dialogue).toHaveTextContent('1 / 3')
  fireEvent.keyDown(dialogue, { key: 'Escape' })
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
})

test('autre version : POST puis progression', async () => {
  const fetch = serveur([PRET])
  ouvrir()
  fireEvent.click(await screen.findByRole('button', { name: 'Générer une autre version (2 restantes)' }))
  expect(await screen.findByText('Images 12 / 28')).toBeInTheDocument()
  expect(posts(fetch)).toEqual([`/api/commandes/${CODE}/apercu/autre-version`])
})

test('plus de version disponible : le bouton laisse la place au message', async () => {
  serveur([{ ...PRET, regenerations: 2 }])
  ouvrir()
  expect(await screen.findByText('Tu as utilisé tes 2 autres versions.')).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: /autre version/ })).not.toBeInTheDocument()
})

test('modifier mon plan : POST puis écran Plan', async () => {
  const fetch = serveur([PRET], () => reponse(200, { version: 2, valide: false }))
  ouvrir()
  fireEvent.click(await screen.findByRole('button', { name: 'Modifier mon plan' }))
  await vi.waitFor(() => expect(screen.getByTestId('adresse')).toHaveTextContent('/creer/plan'))
  expect(posts(fetch)).toEqual([`/api/commandes/${CODE}/apercu/modifier`])
})

test('trop long : retour au plan sur la diapo choisie', async () => {
  serveur([{ ...base, etat: 'trop_long', diapo: 'd2', message: 'Ce texte est trop long pour tenir sur la diapo : raccourcis-le.' }])
  ouvrir()
  await vi.waitFor(() => expect(screen.getByTestId('adresse')).toHaveTextContent('/creer/plan?diapo=d2'))
})

test('rien de validé : retour au plan', async () => {
  serveur([{ ...base, etat: 'plan' }])
  ouvrir()
  await vi.waitFor(() => expect(screen.getByTestId('adresse')).toHaveTextContent('/creer/plan'))
})

test('échec : message et Réessayer', async () => {
  const fetch = serveur([{ ...base, etat: 'echec', message: 'La fabrication a échoué.' }])
  ouvrir()
  expect(await screen.findByText('La fabrication a échoué.')).toBeInTheDocument()
  fireEvent.click(bouton('Réessayer'))
  expect(await screen.findByText('Images 12 / 28')).toBeInTheDocument()
  expect(posts(fetch)).toEqual([`/api/commandes/${CODE}/apercu/reessayer`])
})

test('transitions et paiement sont annoncés', async () => {
  serveur([PRET])
  ouvrir()
  expect(await screen.findByText(/Les transitions s'animent dans PowerPoint/)).toBeInTheDocument()
  expect(screen.getByText('Paiement : bientôt')).toBeInTheDocument()
})
