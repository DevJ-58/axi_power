// Écran 2 « Toi et ta soutenance » : informations de la couverture et de la soutenance.
// Le brouillon reste dans l'onglet ; tout part au serveur au clic sur « Continuer ».
import { useEffect, useState } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import {
  CommandeFermee, CommandeIntrouvable, ErreurEnvoi, ErreursChamps, HorsLigne, MESSAGE_SERVEUR,
  enregistrerInformations, lireEnvoi,
} from './api.js'
import { ecrireBrouillon, lireBrouillon } from './brouillon.js'
import { BarreFiche, Fiche } from './Fiche.jsx'

const VIDE = {
  whatsapp: '', type_document: 'memoire', theme: '', duree: '15', langue: 'fr',
  nom_etudiant: '', ecole: '', encadreur: '',
}
const TYPES = [['memoire', 'Mémoire'], ['rapport_stage', 'Rapport de stage'], ['expose', 'Exposé'], ['projet', 'Projet']]
const LANGUES = [['fr', 'Français'], ['en', 'English']]
const DUREES = ['10', '15', '20', '30']
// Ordre de l'écran : le premier champ en erreur reçoit le focus.
const IDS = {
  whatsapp: 'wa', type_document: 'type', theme: 'theme', duree: 'duree', langue: 'langue',
  nom_etudiant: 'nom', ecole: 'ecole', encadreur: 'enc', logo: 'logo',
}
const LOGO_MAX = 2 * 1024 * 1024
const MESSAGE_LOGO = 'Envoie le logo en PNG ou JPEG, de 2 Mo au maximum.'

export default function EcranInfos() {
  const code = sessionStorage.getItem('axi_commande')
  if (!code) return <Navigate to="/creer" replace />
  return <Formulaire code={code} />
}

function Formulaire({ code }) {
  const naviguer = useNavigate()
  const [depart] = useState(() => {
    const b = lireBrouillon()
    const meme = b?.code === code
    return {
      champs: { ...VIDE, ...(b?.champs ?? {}) },
      logoEnregistre: meme && !!b.logoEnregistre,
      // Un logo choisi (ou enregistré sur une autre commande) est à rechoisir : l'écran le dit.
      logoPerdu: !!b && (meme ? !!b.logoChoisi : !!(b.logoChoisi || b.logoEnregistre)),
    }
  })
  const [champs, setChamps] = useState(depart.champs)
  const [erreurs, setErreurs] = useState({})
  const [alerte, setAlerte] = useState('')
  const [envoi, setEnvoi] = useState(false)
  const [logo, setLogo] = useState(null)
  const [logoEnregistre] = useState(depart.logoEnregistre)
  const [logoPerdu, setLogoPerdu] = useState(depart.logoPerdu)
  const [retirer, setRetirer] = useState(false)
  const [commande, setCommande] = useState(null)

  // La fiche affiche le document, ses pages et son prix ; une commande pas prête renvoie à l'écran 1.
  useEffect(() => {
    let fini = false
    lireEnvoi(code).then(r => {
      if (fini) return
      if (r.etat === 'pret') setCommande(r)
      else naviguer('/creer', { replace: true })
    }).catch(e => { if (!fini && e instanceof CommandeIntrouvable) naviguer('/creer', { replace: true }) })
    return () => { fini = true }
  }, [code, naviguer])

  // Après une réponse du serveur avec des erreurs, le premier champ fautif reçoit le focus.
  useEffect(() => {
    const premier = Object.keys(IDS).find(nom => erreurs[nom])
    if (premier) document.getElementById(IDS[premier])?.focus()
  }, [erreurs])

  const garder = (suite, logoChoisi = !!logo || logoPerdu) => ecrireBrouillon(code, suite, { logoChoisi, logoEnregistre })

  function changer(nom, valeur) {
    const suite = { ...champs, [nom]: valeur }
    setChamps(suite)
    garder(suite)
  }

  function choisirLogo(fichier) {
    if (!fichier) return
    if (fichier.size > LOGO_MAX) {
      setLogo(null); setErreurs(e => ({ ...e, logo: MESSAGE_LOGO })); return
    }
    setLogo(fichier); setLogoPerdu(false); setRetirer(false)
    setErreurs(e => Object.fromEntries(Object.entries(e).filter(([nom]) => nom !== 'logo')))
    garder(champs, true)
  }

  async function continuer() {
    setEnvoi(true); setAlerte('')
    try {
      const r = await enregistrerInformations(code, champs, logo, retirer)
      ecrireBrouillon(code, champs, { logoChoisi: false, logoEnregistre: r.logo })
      naviguer('/creer/style')
    } catch (e) {
      if (e instanceof ErreursChamps) setErreurs(e.erreurs)
      else if (e instanceof CommandeIntrouvable) naviguer('/creer', { replace: true })
      else setAlerte(e instanceof CommandeFermee || e instanceof HorsLigne || e instanceof ErreurEnvoi ? e.message : MESSAGE_SERVEUR)
      setEnvoi(false)
    }
  }

  const classe = nom => `champ${erreurs[nom] ? ' faux' : ''}`
  const invalide = nom => (erreurs[nom] ? 'true' : undefined)
  const indic = (nom, aide) => (erreurs[nom] || aide) && (
    <div className="indic" id={`${IDS[nom]}-msg`}>{erreurs[nom] ? <span>{erreurs[nom]}</span> : aide}</div>
  )
  const decrit = nom => `${IDS[nom]}-msg`
  const choix = (nom, options) => (
    <div className="choix" role="group" aria-labelledby={`${IDS[nom]}-titre`} id={IDS[nom]} tabIndex={-1}>
      {options.map(([valeur, texte]) => (
        <button key={valeur} type="button" aria-pressed={champs[nom] === valeur} onClick={() => changer(nom, valeur)}>{texte}</button>
      ))}
    </div>
  )
  const nomType = TYPES.find(([v]) => v === champs.type_document)?.[1] ?? null
  const fiche = { nom: commande?.nom_fichier ?? null, pages: commande?.pages ?? null, prix: commande?.prix ?? null, code, type: nomType }

  return (
    <section className="ecran actif" aria-labelledby="t-infos">
      <div className="grille avec-fiche">
        <form onSubmit={e => { e.preventDefault(); continuer() }} noValidate>
          <h1 className="titre-ecran anton" id="t-infos">Toi et ta soutenance</h1>
          <p className="chapo">Ces informations vont sur la couverture et guident le plan. Pas de compte à créer.</p>

          <fieldset className="groupe">
            <legend>Pour te retrouver</legend>
            <p className="pourquoi">Ton numéro et ton code de suivi te permettent de reprendre ta commande pendant 7 jours.</p>
            <div className={classe('whatsapp')}>
              <label htmlFor="wa">Numéro WhatsApp</label>
              <div className="tel-champ"><span>+225</span>
                <input id="wa" inputMode="tel" autoComplete="tel" placeholder="07 00 00 00 00" value={champs.whatsapp}
                  aria-invalid={invalide('whatsapp')} aria-describedby={decrit('whatsapp')}
                  onChange={e => changer('whatsapp', e.target.value)} /></div>
              {indic('whatsapp', <span>On ne t'écrit que pour ta commande.</span>)}
            </div>
          </fieldset>

          <fieldset className="groupe">
            <legend>Ta soutenance</legend>
            <div className="champs">
              <div className={classe('type_document')}><label id="type-titre">Type de document</label>
                {choix('type_document', TYPES)}{indic('type_document')}</div>
              <div className={classe('theme')}>
                <label htmlFor="theme">Thème</label>
                <input id="theme" maxLength={90} value={champs.theme} aria-invalid={invalide('theme')}
                  aria-describedby={decrit('theme')} onChange={e => changer('theme', e.target.value)} />
                <div className="indic" id="theme-msg">
                  <span>{erreurs.theme ?? 'Le titre de ton mémoire ou de ton exposé.'}</span>
                  <span>{champs.theme.length} / 90</span>
                </div>
              </div>
              <div className="champs deux">
                <div className={classe('duree')}><label htmlFor="duree">Durée de ta présentation</label>
                  <select id="duree" value={champs.duree} onChange={e => changer('duree', e.target.value)}>
                    {DUREES.map(d => <option key={d} value={d}>{d} minutes</option>)}
                  </select>{indic('duree')}</div>
                <div className={classe('langue')}><label id="langue-titre">Langue des diapos</label>
                  {choix('langue', LANGUES)}{indic('langue')}</div>
              </div>
            </div>
          </fieldset>

          <fieldset className="groupe">
            <legend>Sur la couverture</legend>
            <div className="champs deux">
              <div className={classe('nom_etudiant')}><label htmlFor="nom">Ton nom</label>
                <input id="nom" placeholder="Prénom et nom" autoComplete="name" value={champs.nom_etudiant}
                  aria-invalid={invalide('nom_etudiant')} aria-describedby={decrit('nom_etudiant')}
                  onChange={e => changer('nom_etudiant', e.target.value)} />{indic('nom_etudiant')}</div>
              <div className={classe('ecole')}><label htmlFor="ecole">École ou université</label>
                <input id="ecole" placeholder="Nom de l'établissement" value={champs.ecole}
                  aria-invalid={invalide('ecole')} aria-describedby={decrit('ecole')}
                  onChange={e => changer('ecole', e.target.value)} />{indic('ecole')}</div>
              <div className={classe('encadreur')}><label htmlFor="enc">Encadreur <small>(facultatif)</small></label>
                <input id="enc" placeholder="Nom de l'encadreur" value={champs.encadreur}
                  aria-invalid={invalide('encadreur')} aria-describedby={decrit('encadreur')}
                  onChange={e => changer('encadreur', e.target.value)} />{indic('encadreur')}</div>
              <div className={classe('logo')}>
                {logoEnregistre && !retirer && !logo ? (
                  <>
                    <span className="label-logo">Logo de l'école</span>
                    <div className="indic"><span>Logo enregistré</span>
                      <button type="button" className="retour" onClick={() => setRetirer(true)}>Retirer</button></div>
                  </>
                ) : (
                  <>
                    <label htmlFor="logo">Logo de l'école <small>(facultatif)</small></label>
                    <input id="logo" type="file" accept="image/png,image/jpeg" aria-invalid={invalide('logo')}
                      aria-describedby={decrit('logo')} onChange={e => choisirLogo(e.target.files[0])} />
                    {indic('logo', logoPerdu ? <span>Choisis à nouveau ton logo.</span> : <span>PNG ou JPEG, 2 Mo au maximum.</span>)}
                  </>
                )}
              </div>
            </div>
          </fieldset>

          {alerte && <div className="alerte erreur" role="alert"><span className="ico">!</span><div>{alerte}</div></div>}

          <div className="actions">
            <button type="submit" className="bouton" disabled={envoi}>Continuer</button>
            <button type="button" className="retour" onClick={() => naviguer('/creer')}>Retour</button>
          </div>
        </form>
        <Fiche {...fiche} />
      </div>
      <BarreFiche {...fiche} />
    </section>
  )
}
