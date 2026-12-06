import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import App from '../App.jsx'

const CODE = 'AXI-2345-6789-ABCD'
const PRET = {
  etat: 'pret', nom_fichier: 'memoire.pdf', taille: 2202009, pages: 34, prix: 5000,
  tarifs: [{ pages_min: 21, pages_max: 50, prix: 5000 }],
}
const reponse = (status, corps) => Promise.resolve({ ok: status < 300, status, json: async () => corps })

// Simule le serveur : GET (état de l'envoi) renvoie PRET ; PUT renvoie `infos`.
function serveur(infos = reponse(200, { enregistre: true, logo: false })) {
  const fetch = vi.fn((url, options) => (options?.method === 'PUT' ? infos : reponse(200, PRET)))
  vi.stubGlobal('fetch', fetch)
  return fetch
}

const ouvrir = () => render(<MemoryRouter initialEntries={['/creer/informations']}><App /></MemoryRouter>)
const champ = nom => screen.getByLabelText(nom)
const taper = (nom, valeur) => fireEvent.change(champ(nom), { target: { value: valeur } })

function remplir() {
  taper('Numéro WhatsApp', '07 00 00 00 00')
  taper('Thème', 'Irriguer juste')
  taper('Ton nom', 'Awa Koné')
  taper('École ou université', 'INP-HB')
}

const corpsDuPut = fetch => fetch.mock.calls.find(([, o]) => o?.method === 'PUT')[1].body

beforeEach(() => sessionStorage.setItem('axi_commande', CODE))
afterEach(() => { vi.unstubAllGlobals(); sessionStorage.clear() })

test('saisie puis Continuer : envoi et passage au style', async () => {
  const fetch = serveur()
  ouvrir()
  await screen.findByText('34')  // la fiche affiche les pages de la commande
  remplir()
  fireEvent.click(screen.getByRole('button', { name: 'Rapport de stage' }))
  expect(screen.getByRole('button', { name: 'Rapport de stage' })).toHaveAttribute('aria-pressed', 'true')
  fireEvent.click(screen.getByRole('button', { name: 'Continuer' }))
  expect(await screen.findByRole('heading', { name: 'Choisis ton style' })).toBeInTheDocument()
  const [url, options] = fetch.mock.calls.find(([, o]) => o?.method === 'PUT')
  expect(url).toBe(`/api/commandes/${CODE}/informations`)
  expect(Object.fromEntries(options.body)).toEqual({
    whatsapp: '07 00 00 00 00', type_document: 'rapport_stage', theme: 'Irriguer juste', duree: '15',
    langue: 'fr', nom_etudiant: 'Awa Koné', ecole: 'INP-HB', encadreur: '',
  })
})

test('erreurs du serveur sous les bons champs', async () => {
  serveur(reponse(422, { erreurs: {
    whatsapp: 'Ton numéro doit avoir 10 chiffres et commencer par 01, 05 ou 07.',
    theme: 'Écris le thème de ta soutenance (3 à 90 caractères).',
  } }))
  ouvrir()
  await screen.findByText('34')
  fireEvent.click(screen.getByRole('button', { name: 'Continuer' }))
  expect(await screen.findByText('Ton numéro doit avoir 10 chiffres et commencer par 01, 05 ou 07.')).toBeInTheDocument()
  expect(screen.getByText('Écris le thème de ta soutenance (3 à 90 caractères).')).toBeInTheDocument()
  expect(champ('Numéro WhatsApp').closest('.champ')).toHaveClass('faux')
  expect(champ('Thème').closest('.champ')).toHaveClass('faux')
  expect(champ('Ton nom').closest('.champ')).not.toHaveClass('faux')
  expect(champ('Numéro WhatsApp')).toHaveFocus()
  expect(champ('Numéro WhatsApp')).toHaveAttribute('aria-invalid', 'true')
})

test('brouillon repris après rafraîchissement, logo à rechoisir', async () => {
  serveur()
  ouvrir()
  await screen.findByText('34')
  remplir()
  const logo = new File(['x'], 'logo.png', { type: 'image/png' })
  fireEvent.change(champ("Logo de l'école (facultatif)"), { target: { files: [logo] } })
  cleanup()
  ouvrir()
  await screen.findByText('34')
  expect(champ('Numéro WhatsApp')).toHaveValue('07 00 00 00 00')
  expect(champ('Thème')).toHaveValue('Irriguer juste')
  expect(screen.getByText('Choisis à nouveau ton logo.')).toBeInTheDocument()
})

test('nouvelle commande : les champs reviennent, le logo est à rechoisir', async () => {
  sessionStorage.setItem('axi_infos', JSON.stringify({
    code: 'AXI-AUTR-ECOM-MAND', champs: { whatsapp: '05 11 22 33 44', nom_etudiant: 'Awa Koné', theme: 'Ancien thème' },
    logoChoisi: true, logoEnregistre: true,
  }))
  serveur()
  ouvrir()
  await screen.findByText('34')
  expect(champ('Numéro WhatsApp')).toHaveValue('05 11 22 33 44')
  expect(champ('Ton nom')).toHaveValue('Awa Koné')
  expect(screen.queryByText('Logo enregistré')).toBeNull()  // le logo appartenait à l'autre commande
  expect(screen.getByText('Choisis à nouveau ton logo.')).toBeInTheDocument()  // l'écran dit de le rechoisir
})

test('logo enregistré puis retiré', async () => {
  const fetch = serveur(reponse(200, { enregistre: true, logo: false }))
  sessionStorage.setItem('axi_infos', JSON.stringify({ code: CODE, champs: {}, logoChoisi: false, logoEnregistre: true }))
  ouvrir()
  expect(await screen.findByText('Logo enregistré')).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Retirer' }))
  remplir()
  fireEvent.click(screen.getByRole('button', { name: 'Continuer' }))
  await screen.findByRole('heading', { name: 'Choisis ton style' })
  expect(corpsDuPut(fetch).get('retirer_logo')).toBe('true')
})

test('logo de plus de 2 Mo : refusé sans envoi', async () => {
  serveur()
  ouvrir()
  await screen.findByText('34')
  const gros = new File(['x'], 'logo.png', { type: 'image/png' })
  Object.defineProperty(gros, 'size', { value: 3 * 1024 * 1024 })
  fireEvent.change(champ("Logo de l'école (facultatif)"), { target: { files: [gros] } })
  expect(screen.getByText('Envoie le logo en PNG ou JPEG, de 2 Mo au maximum.')).toBeInTheDocument()
})

test('commande fermée : message du serveur', async () => {
  serveur(reponse(409, { message: 'Ton analyse a commencé : tes informations ne peuvent plus changer.' }))
  ouvrir()
  await screen.findByText('34')
  remplir()
  fireEvent.click(screen.getByRole('button', { name: 'Continuer' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('Ton analyse a commencé')
})

test('hors ligne : message et brouillon gardé', async () => {
  vi.stubGlobal('fetch', vi.fn((url, options) => (options?.method === 'PUT'
    ? Promise.reject(new TypeError('Failed to fetch')) : reponse(200, PRET))))
  ouvrir()
  await screen.findByText('34')
  remplir()
  fireEvent.click(screen.getByRole('button', { name: 'Continuer' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('Pas de connexion avec le serveur.')
  expect(JSON.parse(sessionStorage.getItem('axi_infos')).champs.theme).toBe('Irriguer juste')
})

test('sans commande : retour à l écran 1', async () => {
  sessionStorage.clear()
  serveur()
  ouvrir()
  expect(await screen.findByText('Dépose ton mémoire ici')).toBeInTheDocument()
})

test('thème : compteur sous le champ', async () => {
  serveur()
  ouvrir()
  await screen.findByText('34')
  expect(screen.getByText('0 / 90')).toBeInTheDocument()
  taper('Thème', 'Irriguer juste')
  expect(screen.getByText('14 / 90')).toBeInTheDocument()
})

test('rafraîchir, taper, rafraîchir : le logo reste à rechoisir', async () => {
  serveur()
  ouvrir()
  await screen.findByText('34')
  fireEvent.change(champ("Logo de l'école (facultatif)"), { target: { files: [new File(['x'], 'logo.png', { type: 'image/png' })] } })
  cleanup()
  ouvrir()
  await screen.findByText('34')
  taper('Thème', 'Irriguer juste')
  cleanup()
  ouvrir()
  await screen.findByText('34')
  expect(screen.getByText('Choisis à nouveau ton logo.')).toBeInTheDocument()
})
