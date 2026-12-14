import { fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import App from '../App.jsx'

const CODE = 'AXI-2345-6789-ABCD'
const reponse = (status, corps) => Promise.resolve({ ok: status < 300, status, json: async () => corps })

const FORMES = {
  communs: [{ cle: 'titre', type: 'texte', limite: 70 }, { cle: 'notes', type: 'texte', limite: 1500, facultatif: true }],
  formes: {
    points_cles: [{ cle: 'puces', type: 'objets', min: 2, max: 5, champs: [{ cle: 'titre', limite: 22 }, { cle: 'texte', limite: 80 }] }],
    chiffres_cles: [{ cle: 'valeurs', type: 'objets', min: 2, max: 4, champs: [{ cle: 'valeur', limite: 10 }, { cle: 'libelle', limite: 60 }] }],
    graphique: [{ cle: 'donnees', type: 'graphique', limite: 24 }],
  },
  limites: { titre: 70 },
}

function plan(changes = {}) {
  return {
    version: 1, valide: false, nb_diapos: 3,
    parties: [
      { titre: 'Le constat', accroche: '', images: [], diapos: [
        { id: 'd1', type: 'points_cles', titre: 'Perdre moins d’eau', notes: 'On perd 40 %.', pages: [1], source: 'p. 1',
          puces: [{ titre: 'Constat', texte: '40 % perdus' }, { titre: 'Cause', texte: 'Évaporation du sol' }] },
        { id: 'd2', type: 'chiffres_cles', titre: 'Les chiffres', notes: '', pages: [1, 2], source: 'p. 1-2',
          valeurs: [{ valeur: '40 %', libelle: 'eau perdue' }, { valeur: '99 kg', libelle: 'par planche' }],
          bloquee: { raison: 'chiffre_inconnu', nombres: ['99'] } },
      ] },
      { titre: 'La solution', accroche: '', images: [], diapos: [
        { id: 'd3', type: 'points_cles', titre: 'Arroser juste', notes: '', pages: [3], source: 'p. 3',
          puces: [{ titre: 'Capteur', texte: 'Mesure le sol' }, { titre: 'Vanne', texte: 'Ouvre seule' }] },
      ] },
    ],
    conclusion: { phrase: 'Chaque goutte compte.', bilan: [], perspectives: [] },
    notes_fixes: { couverture: '', sommaire: '', intercalaires: ['', ''] },
    fixes: { couverture: 'Irriguer juste', conclusion: true },
    alertes: [{ type: 'chiffre_inconnu', diapo: 'd2', message: 'Vérifie ce chiffre : 99. Il n’est pas écrit dans tes pages.' },
      { type: 'manquante', diapo: null, message: 'Ton document n’a pas de partie « Discussion ».' }],
    ...changes,
  }
}

// Simule le serveur : GET plan et formes ; chaque écriture renvoie `ecriture` (le plan, ou un refus).
function serveur(lu = plan(), ecriture = () => reponse(200, plan({ version: 2 }))) {
  const fetch = vi.fn((url, options) => {
    if (url === '/api/formes') return reponse(200, FORMES)
    if (!options?.method || options.method === 'GET') return reponse(200, lu)
    return ecriture(url, options)
  })
  vi.stubGlobal('fetch', fetch)
  return fetch
}

const ouvrir = () => render(<MemoryRouter initialEntries={['/creer/plan']}><App /></MemoryRouter>)
const bouton = nom => screen.getByRole('button', { name: nom })
const ecritures = fetch => fetch.mock.calls.filter(([, o]) => o?.method && o.method !== 'GET')

beforeEach(() => sessionStorage.setItem('axi_commande', CODE))
afterEach(() => { vi.unstubAllGlobals(); sessionStorage.clear() })

test('liste par partie avec page source et étiquettes', async () => {
  serveur()
  ouvrir()
  expect(await screen.findByRole('heading', { name: 'Vérifie ton plan' })).toBeInTheDocument()
  expect(screen.getByRole('heading', { name: /Le constat/ })).toBeInTheDocument()
  expect(screen.getByText('3 diapos')).toBeInTheDocument()
  expect(screen.getByText('1 diapo à vérifier')).toBeInTheDocument()
  expect(screen.getByText(/pas de partie « Discussion »/)).toBeInTheDocument()
  expect(screen.getAllByText('p. 1-2').length).toBeGreaterThan(0)
})

test('éditer une puce et enregistrer envoie la diapo et la version', async () => {
  const fetch = serveur()
  ouvrir()
  const champ = await screen.findByLabelText('Puce 1, texte')
  fireEvent.change(champ, { target: { value: 'Près de 40 % perdus' } })
  fireEvent.click(bouton('Enregistrer'))
  await screen.findByText('Diapo enregistrée.')
  const [url, options] = ecritures(fetch)[0]
  expect(url).toBe(`/api/commandes/${CODE}/plan/diapos/d1`)
  const corps = JSON.parse(options.body)
  expect(corps.version).toBe(1)
  expect(corps.diapo.puces[0].texte).toBe('Près de 40 % perdus')
})

test('erreur du serveur affichée sous le champ', async () => {
  serveur(plan(), () => reponse(422, { erreurs: { 'puces.0.texte': 'Trop long : 81 caractères pour 80 au plus.', chiffres: 'Vérifie ce chiffre : 45.' } }))
  ouvrir()
  fireEvent.change(await screen.findByLabelText('Puce 1, texte'), { target: { value: 'x'.repeat(81) } })
  fireEvent.click(bouton('Enregistrer'))
  expect(await screen.findByText('Trop long : 81 caractères pour 80 au plus.')).toBeInTheDocument()
  expect(screen.getByText('Vérifie ce chiffre : 45.')).toBeInTheDocument()
})

test('compteur de caractères', async () => {
  serveur()
  ouvrir()
  await screen.findByLabelText('Puce 1, texte')
  expect(screen.getByText('11 / 80')).toBeInTheDocument()
})

test('supprimer demande confirmation', async () => {
  const fetch = serveur()
  ouvrir()
  fireEvent.click(await screen.findByRole('button', { name: 'Supprimer cette diapo' }))
  expect(ecritures(fetch)).toHaveLength(0)
  fireEvent.click(bouton('Oui, supprimer'))
  await screen.findByText('Diapo supprimée.')
  expect(ecritures(fetch)[0][0]).toBe(`/api/commandes/${CODE}/plan/diapos/d1?version=1`)
  expect(ecritures(fetch)[0][1].method).toBe('DELETE')
})

test('descendre une diapo appelle ordre', async () => {
  const fetch = serveur()
  ouvrir()
  fireEvent.click(await screen.findByRole('button', { name: 'Descendre « Perdre moins d’eau »' }))
  await screen.findByText('Ordre enregistré.')
  const [url, options] = ecritures(fetch)[0]
  expect(url).toBe(`/api/commandes/${CODE}/plan/ordre`)
  expect(JSON.parse(options.body).parties).toEqual([['d2', 'd1'], ['d3']])
})

test('valider désactivé tant qu une diapo est bloquée', async () => {
  serveur()
  ouvrir()
  expect(await screen.findByRole('button', { name: 'Valider et voir l’aperçu' })).toBeDisabled()
  expect(screen.getByText(/Corrige ou supprime les diapos en rouge/)).toBeInTheDocument()
})

test('changements non enregistrés : avertissement en changeant de diapo', async () => {
  serveur()
  ouvrir()
  fireEvent.change(await screen.findByLabelText('Puce 1, texte'), { target: { value: 'Autre' } })
  fireEvent.click(screen.getByRole('button', { name: /Arroser juste/ }))
  expect(await screen.findByText('Tu as des changements non enregistrés.')).toBeInTheDocument()
  fireEvent.click(bouton('Abandonner'))
  expect(await screen.findByDisplayValue('Mesure le sol')).toBeInTheDocument()
})

test('plan validé : bouton Modifier mon plan', async () => {
  const fetch = serveur(plan({ valide: true, alertes: [] }), () => reponse(200, plan({ version: 3 })))
  ouvrir()
  fireEvent.click(await screen.findByRole('button', { name: 'Modifier mon plan' }))
  await screen.findByLabelText('Puce 1, texte')
  expect(ecritures(fetch)[0][0]).toBe(`/api/commandes/${CODE}/plan/rouvrir`)
  expect(within(document.body).queryByRole('button', { name: 'Modifier mon plan' })).toBeNull()
})

test('valider mène à l’aperçu, en haut de la page', async () => {
  serveur(plan({ alertes: [], parties: plan().parties.map(p => ({ ...p, diapos: p.diapos.map(({ bloquee, ...d }) => d) })) }),
    () => reponse(200, plan({ valide: true, version: 2 })))
  const monter = vi.fn()
  window.scrollTo = monter
  ouvrir()
  fireEvent.click(await screen.findByRole('button', { name: 'Valider et voir l’aperçu' }))
  expect(await screen.findByRole('heading', { name: 'Ton aperçu' })).toBeInTheDocument()
  expect(monter).toHaveBeenLastCalledWith(0, 0)
  expect(monter.mock.calls.length).toBeGreaterThan(1)
})

test('déplacer une autre diapo garde les changements non enregistrés', async () => {
  serveur()
  ouvrir()
  fireEvent.change(await screen.findByLabelText('Puce 1, texte'), { target: { value: 'Mon texte à moi' } })
  fireEvent.click(bouton('Monter « Les chiffres »'))
  await screen.findByText('Ordre enregistré.')
  expect(screen.getByLabelText('Puce 1, texte')).toHaveValue('Mon texte à moi')
  expect(bouton('Enregistrer')).toBeEnabled()
})

test('partie : si la note est refusée, la version suit et le texte reste', async () => {
  let n = 0
  const fetch = serveur(plan(), (url) => {
    n += 1
    if (url.endsWith('/notes-fixes')) return reponse(422, { erreurs: { 'intercalaires.0': 'Vérifie ce chiffre : 73.' } })
    return reponse(200, plan({ version: 1 + n }))
  })
  ouvrir()
  fireEvent.click((await screen.findAllByRole('button', { name: /Titre et accroche de la partie/ }))[0])
  fireEvent.change(screen.getByLabelText('Tes notes d’orateur pour l’intercalaire'), { target: { value: 'Un gain de 73 %' } })
  fireEvent.click(bouton('Enregistrer'))
  expect(await screen.findByText('Vérifie ce chiffre : 73.')).toBeInTheDocument()
  expect(screen.getByLabelText('Tes notes d’orateur pour l’intercalaire')).toHaveValue('Un gain de 73 %')
  fireEvent.click(bouton('Enregistrer'))
  await vi.waitFor(() => expect(ecritures(fetch).length).toBe(4))
  expect(JSON.parse(ecritures(fetch)[2][1].body).version).toBe(2)
})

test('graphique : une valeur décimale se tape et part en nombre', async () => {
  const graphique = { id: 'd9', type: 'graphique', titre: 'Débit', notes: '', pages: [2], source: 'p. 2', forme: 'colonnes',
    categories: ['Janvier', 'Février'], valeurs: [120, 135], serie: 'Débit' }
  const fetch = serveur(plan({ alertes: [], parties: [{ titre: 'Le constat', accroche: '', images: [], diapos: [graphique] }] }))
  ouvrir()
  const champ = await screen.findByLabelText('Valeur 1')
  fireEvent.change(champ, { target: { value: '12.' } })
  expect(champ).toHaveValue('12.')
  fireEvent.change(champ, { target: { value: '12,5' } })
  fireEvent.click(bouton('Enregistrer'))
  await screen.findByText('Diapo enregistrée.')
  expect(JSON.parse(ecritures(fetch)[0][1].body).diapo.valeurs).toEqual([12.5, 135])
})

const ouvrirSur = adresse => render(<MemoryRouter initialEntries={[adresse]}><App /></MemoryRouter>)
const TROP_LONG = 'Ce texte est trop long pour tenir sur la diapo : raccourcis-le.'
const sansBlocage = () => plan().parties.map(p => ({ ...p, diapos: p.diapos.map(({ bloquee, ...d }) => d) }))

test('?diapo= ouvre la diapo choisie', async () => {
  serveur()
  ouvrirSur('/creer/plan?diapo=d3')
  expect(await screen.findByRole('button', { name: /Arroser juste/ })).toHaveAttribute('aria-current', 'true')
})

test('partie trop longue : en rouge avec le message, Valider désactivé', async () => {
  const parties = sansBlocage()
  parties[1].bloquee = { raison: 'trop_long', message: TROP_LONG }
  serveur(plan({ parties, alertes: [{ type: 'trop_long', diapo: 'partie:2', message: TROP_LONG }] }))
  ouvrirSur('/creer/plan?diapo=partie:2')
  expect(await screen.findByText(TROP_LONG)).toBeInTheDocument()
  expect(bouton('Valider et voir l’aperçu')).toBeDisabled()
  expect(screen.getAllByText('à raccourcir')).toHaveLength(1)
})

test('conclusion trop longue : en rouge, Valider désactivé', async () => {
  serveur(plan({ parties: sansBlocage(), conclusion: { phrase: 'Chaque goutte compte.', bloquee: { raison: 'trop_long', message: TROP_LONG } },
    alertes: [{ type: 'trop_long', diapo: 'conclusion', message: TROP_LONG }] }))
  ouvrirSur('/creer/plan?diapo=conclusion')
  expect(await screen.findByText(TROP_LONG)).toBeInTheDocument()
  expect(bouton('Valider et voir l’aperçu')).toBeDisabled()
  expect(screen.getByText(/Corrige ou supprime les diapos en rouge/)).toBeInTheDocument()
})
