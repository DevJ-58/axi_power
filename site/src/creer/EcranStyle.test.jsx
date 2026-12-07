import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import App from '../App.jsx'

const CODE = 'AXI-2345-6789-ABCD'
const PRET = {
  etat: 'pret', nom_fichier: 'memoire.pdf', taille: 2202009, pages: 34, prix: 5000,
  tarifs: [{ pages_min: 21, pages_max: 50, prix: 5000 }],
}
const reponse = (status, corps) => Promise.resolve({ ok: status < 300, status, json: async () => corps })

// Simule le serveur : GET (état de l'envoi) renvoie PRET ; PUT renvoie `style`.
function serveur(style = reponse(200, { enregistre: true })) {
  const fetch = vi.fn((url, options) => (options?.method === 'PUT' ? style : reponse(200, PRET)))
  vi.stubGlobal('fetch', fetch)
  return fetch
}

const ouvrir = () => render(<MemoryRouter initialEntries={['/creer/style']}><App /></MemoryRouter>)
const bouton = nom => screen.getByRole('button', { name: nom })
const curseur = () => screen.getByRole('slider', { name: 'Nombre de diapos' })
const duree = d => sessionStorage.setItem('axi_infos', JSON.stringify({ code: CODE, champs: { duree: String(d) } }))
const lancer = () => fireEvent.click(bouton("Lancer l'analyse"))
const caseIA = () => screen.getByRole('checkbox')
const accepter = () => fireEvent.click(caseIA())
const corpsDuPut = fetch => JSON.parse(fetch.mock.calls.find(([, o]) => o?.method === 'PUT')[1].body)

beforeEach(() => { sessionStorage.setItem('axi_commande', CODE); duree(15) })
afterEach(() => { vi.unstubAllGlobals(); sessionStorage.clear() })

test('templates : Sève choisi, les deux autres arrivent bientôt', async () => {
  serveur()
  ouvrir()
  await screen.findByText('34')
  expect(bouton(/Sève/)).toHaveAttribute('aria-pressed', 'true')
  for (const nom of [/Monolithe/, /Orbite/]) {
    expect(bouton(nom)).toBeDisabled()
    expect(within(bouton(nom)).getByText('Bientôt')).toBeInTheDocument()
  }
})

test('palette : Vert par défaut, Bleu au clic', async () => {
  serveur()
  ouvrir()
  await screen.findByText('34')
  expect(bouton('Vert')).toHaveAttribute('aria-pressed', 'true')
  fireEvent.click(bouton('Bleu'))
  expect(bouton('Bleu')).toHaveAttribute('aria-pressed', 'true')
  expect(bouton('Vert')).toHaveAttribute('aria-pressed', 'false')
})

test('nombre de diapos conseillé selon la durée', async () => {
  serveur()
  ouvrir()
  await screen.findByText('34')
  expect(curseur()).toHaveValue('20')
  expect(screen.getByText(/Pour 15 minutes, on conseille environ 20 diapos\./)).toBeInTheDocument()
  cleanup()
  duree(30)
  ouvrir()
  await screen.findByText('34')
  expect(curseur()).toHaveValue('30')
  expect(screen.getByText(/Pour 30 minutes, on conseille environ 30 diapos\./)).toBeInTheDocument()
})

test('curseur non touché : il suit la durée ; touché : il garde sa valeur', async () => {
  serveur()
  ouvrir()
  await screen.findByText('34')
  fireEvent.click(bouton('Rouge'))  // un autre choix ne fige pas le nombre
  cleanup()
  duree(10)
  ouvrir()
  await screen.findByText('34')
  expect(curseur()).toHaveValue('14')
  fireEvent.change(curseur(), { target: { value: '12' } })
  expect(screen.getByText('12', { selector: 'output' })).toBeInTheDocument()
  cleanup()
  duree(30)
  ouvrir()
  await screen.findByText('34')
  expect(curseur()).toHaveValue('12')
  expect(bouton('Rouge')).toHaveAttribute('aria-pressed', 'true')  // choix repris après rafraîchissement
})

test('Lancer l analyse : envoi des choix puis étape suivante', async () => {
  const fetch = serveur()
  ouvrir()
  await screen.findByText('34')
  accepter()
  lancer()
  expect(await screen.findByRole('heading', { name: 'On lit ton document' })).toBeInTheDocument()
  const [url, options] = fetch.mock.calls.find(([, o]) => o?.method === 'PUT')
  expect(url).toBe(`/api/commandes/${CODE}/style`)
  expect(options.headers['Content-Type']).toBe('application/json')
  expect(corpsDuPut(fetch)).toEqual({ template: 'seve', palette: 'vert', nb_diapos: 20, consentement_ia: true })
})

test('la fiche affiche le template et le nombre de diapos', async () => {
  serveur()
  ouvrir()
  await screen.findByText('34')
  const fiche = screen.getByRole('complementary', { name: 'Ta commande' })
  expect(within(fiche).getByText('Sève')).toBeInTheDocument()
  expect(within(fiche).getByText('20')).toBeInTheDocument()
})

test('erreur du serveur sous le bon groupe', async () => {
  serveur(reponse(422, { erreurs: { nb_diapos: 'Choisis entre 8 et 30 diapos.' } }))
  ouvrir()
  await screen.findByText('34')
  accepter()
  lancer()
  expect(await screen.findByText('Choisis entre 8 et 30 diapos.')).toBeInTheDocument()
  expect(curseur()).toHaveFocus()
})

test('commande fermée ou informations manquantes : message du serveur', async () => {
  serveur(reponse(409, { message: "Remplis d'abord tes informations. Reviens à l'étape 2." }))
  ouvrir()
  await screen.findByText('34')
  accepter()
  lancer()
  expect(await screen.findByRole('alert')).toHaveTextContent("Remplis d'abord tes informations.")
})

test('hors ligne : message et choix gardés', async () => {
  vi.stubGlobal('fetch', vi.fn((url, options) => (options?.method === 'PUT'
    ? Promise.reject(new TypeError('Failed to fetch')) : reponse(200, PRET))))
  ouvrir()
  await screen.findByText('34')
  fireEvent.click(bouton('Bleu'))
  accepter()
  lancer()
  expect(await screen.findByRole('alert')).toHaveTextContent('Pas de connexion avec le serveur.')
  expect(JSON.parse(sessionStorage.getItem('axi_style')).palette).toBe('bleu')
})

test('Retour : écran 2', async () => {
  serveur()
  ouvrir()
  await screen.findByText('34')
  fireEvent.click(bouton('Retour'))
  expect(await screen.findByRole('heading', { name: 'Toi et ta soutenance' })).toBeInTheDocument()
})

test('sans commande : retour à l écran 1', async () => {
  sessionStorage.clear()
  serveur()
  ouvrir()
  expect(await screen.findByText('Dépose ton mémoire ici')).toBeInTheDocument()
})

test('deux choix très rapprochés : aucun n est perdu', async () => {
  const fetch = serveur()
  ouvrir()
  await screen.findByText('34')
  act(() => {  // un clic puis un glissement traités ensemble, avant que l'écran ne se redessine
    bouton('Bleu').click()
    const s = curseur()
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(s, '18')
    s.dispatchEvent(new Event('input', { bubbles: true }))
  })
  accepter()
  lancer()
  await screen.findByRole('heading', { name: 'On lit ton document' })
  expect(corpsDuPut(fetch)).toEqual({ template: 'seve', palette: 'bleu', nb_diapos: 18, consentement_ia: true })
})

test('case de consentement : texte exact, non cochée, obligatoire', async () => {
  const fetch = serveur()
  ouvrir()
  await screen.findByText('34')
  expect(screen.getByLabelText("J'accepte que le texte de mon document soit envoyé à Google Gemini pour être analysé. Google peut s'en servir pour améliorer ses services. Mon nom, mon école, mon encadreur, mes e-mails et numéros de téléphone sont retirés avant l'envoi.")).not.toBeChecked()
  lancer()
  expect(await screen.findByText("Coche la case pour lancer l'analyse.")).toBeInTheDocument()
  expect(caseIA()).toHaveFocus()
  expect(fetch.mock.calls.some(([, o]) => o?.method === 'PUT')).toBe(false)  // rien envoyé sans accord
})

test('case refusée par le serveur : message sous la case', async () => {
  serveur(reponse(422, { erreurs: { consentement_ia: "Coche la case pour lancer l'analyse." } }))
  ouvrir()
  await screen.findByText('34')
  accepter()
  lancer()
  expect(await screen.findByText("Coche la case pour lancer l'analyse.")).toBeInTheDocument()
  expect(caseIA()).toHaveFocus()
})

test('case reprise après rafraîchissement', async () => {
  serveur()
  ouvrir()
  await screen.findByText('34')
  accepter()
  cleanup()
  ouvrir()
  await screen.findByText('34')
  expect(caseIA()).toBeChecked()
})

test('case cochée pour une autre commande : pas reprise', async () => {
  sessionStorage.setItem('axi_style', JSON.stringify({ code: 'AXI-1111-2222-3333', consentement: true }))
  serveur()
  ouvrir()
  await screen.findByText('34')
  expect(caseIA()).not.toBeChecked()
})
