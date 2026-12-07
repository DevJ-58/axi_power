import { act, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import App from '../App.jsx'

const CODE = 'AXI-2345-6789-ABCD'
const reponse = (status, corps) => Promise.resolve({ ok: status < 300, status, json: async () => corps })
const ETAPES = [
  { nom: 'Lecture du document', statut: 'fait', detail: '34 pages' },
  { nom: 'Repérage des parties', statut: 'fait', detail: '3 parties trouvées' },
  { nom: 'Résumé partie par partie', statut: 'cours', detail: '2 sur 4', fait: 2, total: 4 },
  { nom: 'Construction du plan des diapos', statut: 'attente', detail: '' },
  { nom: 'Rédaction des diapos : chaque chiffre doit venir de ton document', statut: 'attente', detail: '' },
]
const EN_COURS = { etat: 'en_cours', code: CODE, pages: 34, nb_diapos: 20, etapes: ETAPES }

// Simule le serveur : chaque GET renvoie la réponse suivante de la liste (la dernière ensuite).
function serveur(...etats) {
  const fetch = vi.fn((url, options) => {
    if (options?.method === 'POST') return reponse(200, { continue: true })
    const etat = etats.length > 1 ? etats.shift() : etats[0]
    return etat === 404 ? reponse(404, { message: 'Commande introuvable.' }) : reponse(200, etat)
  })
  vi.stubGlobal('fetch', fetch)
  return fetch
}

const ouvrir = () => render(<MemoryRouter initialEntries={['/creer/analyse']}><App /></MemoryRouter>)
const bouton = nom => screen.getByRole('button', { name: nom })

beforeEach(() => sessionStorage.setItem('axi_commande', CODE))
afterEach(() => { vi.unstubAllGlobals(); vi.useRealTimers(); sessionStorage.clear() })

test('le code et les étapes réelles sont affichés ; le plan attend la fin', async () => {
  serveur(EN_COURS)
  ouvrir()
  expect(await screen.findByText('Résumé partie par partie')).toBeInTheDocument()
  expect(screen.getByText(CODE)).toBeInTheDocument()
  expect(screen.getByText('2 sur 4')).toBeInTheDocument()
  expect(bouton('Voir mon plan')).toBeDisabled()
})

test('le site redemande toutes les 3 secondes et active le plan à la fin', async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  const fetch = serveur(EN_COURS, { etat: 'pret', code: CODE, pages: 34, nb_diapos: 20 })
  ouvrir()
  await screen.findByText('Résumé partie par partie')
  await act(async () => { await vi.advanceTimersByTimeAsync(3000) })
  expect(fetch).toHaveBeenCalledTimes(2)
  expect(bouton('Voir mon plan')).toBeEnabled()
})

test('file d\'attente : la position est dite', async () => {
  serveur({ etat: 'file', code: CODE, position: 4, prochain_essai: '2026-12-07T10:15:00+00:00' })
  ouvrir()
  expect(await screen.findByText(/Beaucoup de demandes en ce moment/)).toBeInTheDocument()
  expect(screen.getByText(/Position dans la file : 4/)).toBeInTheDocument()
})

test('document trop court : continuer avec le nombre possible', async () => {
  const fetch = serveur({ etat: 'ecart', code: CODE, nb_diapos: 20, ecart: { demande: 20, possible: 14 } }, EN_COURS)
  ouvrir()
  expect(await screen.findByText('Ton document est trop court pour 20 diapos.')).toBeInTheDocument()
  fireEvent.click(bouton('Continuer avec 14 diapos'))
  await screen.findByText('Résumé partie par partie')
  expect(fetch.mock.calls.some(([url, o]) => o?.method === 'POST' && url.endsWith('/analyse/continuer'))).toBe(true)
})

test('document trop pauvre et échec : un message et une issue', async () => {
  serveur({ etat: 'trop_pauvre', code: CODE })
  ouvrir()
  expect(await screen.findByText(/pas assez de contenu/)).toBeInTheDocument()
  expect(bouton('Envoyer un document complété')).toBeInTheDocument()
})

test('échec de l\'analyse', async () => {
  serveur({ etat: 'echec', code: CODE })
  ouvrir()
  expect(await screen.findByText(/L'analyse n'a pas pu aboutir/)).toBeInTheDocument()
})

test('commande introuvable : retour à l\'écran 1', async () => {
  serveur(404)
  ouvrir()
  expect(await screen.findByRole('heading', { name: 'Ton document', level: 1 })).toBeInTheDocument()
})

test('erreur du serveur : un message au lieu de « Chargement » sans fin', async () => {
  vi.stubGlobal('fetch', vi.fn(() => reponse(500, {})))
  ouvrir()
  expect(await screen.findByText(/Le serveur n'a pas pu traiter ta demande/)).toBeInTheDocument()
})

test('document trop court : renvoyer un document abandonne cette commande', async () => {
  const fetch = serveur({ etat: 'ecart', code: CODE, nb_diapos: 20, ecart: { demande: 20, possible: 14 } })
  ouvrir()
  await screen.findByText('Ton document est trop court pour 20 diapos.')
  fireEvent.click(bouton('Envoyer un document complété'))
  await screen.findByRole('heading', { name: 'Ton document', level: 1 })
  expect(fetch.mock.calls.some(([url, o]) => o?.method === 'POST' && url.endsWith('/analyse/abandonner'))).toBe(true)
})

test('document sans titres : on dit quoi corriger', async () => {
  serveur({ etat: 'sans_titres', code: CODE })
  ouvrir()
  expect(await screen.findByText(/aucun titre/)).toBeInTheDocument()
  expect(screen.queryByText(/pas assez de contenu/)).not.toBeInTheDocument()
  expect(bouton('Envoyer le document corrigé')).toBeInTheDocument()
})
