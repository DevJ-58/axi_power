// Écran 3 « Choisis ton style » : template, palette et nombre de diapos (textes de la maquette).
// Le brouillon reste dans l'onglet ; les choix partent au serveur au clic sur « Lancer l'analyse ».
import { useEffect, useState } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import {
  CommandeFermee, CommandeIntrouvable, ErreurEnvoi, ErreursChamps, HorsLigne, MESSAGE_SERVEUR,
  enregistrerStyle, lireEnvoi,
} from './api.js'
import { ecrireStyle, lireBrouillon, lireStyle } from './brouillon.js'
import { BarreFiche, Fiche } from './Fiche.jsx'
import { DIAPOS_MAX, DIAPOS_MIN, PALETTES, TEMPLATES, TYPES_DOCUMENT, recommandation } from './style.js'

// Le premier groupe en erreur reçoit le focus.
const IDS = { template: 'modeles', palette: 'palettes', nb_diapos: 'nb', consentement_ia: 'consentement' }
// Texte validé par Bigflo : l'offre gratuite de Gemini peut se servir des textes envoyés.
const ACCORD = "J'accepte que le texte de mon document soit envoyé à Google Gemini pour être analysé. Google peut s'en servir pour améliorer ses services. Mon nom, mon école, mon encadreur, mes e-mails et numéros de téléphone sont retirés avant l'envoi."
const MESSAGE_ACCORD = "Coche la case pour lancer l'analyse."

export default function EcranStyle() {
  const code = sessionStorage.getItem('axi_commande')
  if (!code) return <Navigate to="/creer" replace />
  return <Formulaire code={code} />
}

function Formulaire({ code }) {
  const naviguer = useNavigate()
  const infos = lireBrouillon()?.champs
  const duree = infos?.duree ?? '15'
  const conseil = recommandation(duree)
  const [choix, setChoix] = useState(() => {
    const b = lireStyle()
    const palette = PALETTES.some(p => p.id === b?.palette) ? b.palette : 'vert'
    const nbTouche = !!b?.nbTouche && b.nb >= DIAPOS_MIN && b.nb <= DIAPOS_MAX
    return { template: 'seve', palette, nb: nbTouche ? b.nb : conseil, nbTouche, consentement: b?.code === code && b.consentement === true }
  })
  const [erreurs, setErreurs] = useState({})
  const [alerte, setAlerte] = useState('')
  const [envoi, setEnvoi] = useState(false)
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

  useEffect(() => {
    const premier = Object.keys(IDS).find(nom => erreurs[nom])
    if (premier) document.getElementById(IDS[premier])?.focus()
  }, [erreurs])

  // Chaque changement part du dernier état connu : deux choix rapprochés ne s'écrasent pas.
  const changer = modif => setChoix(avant => ({ ...avant, ...modif }))

  // Le brouillon suit les choix : un rafraîchissement les reprend.
  useEffect(() => { ecrireStyle(code, choix) }, [code, choix])

  async function lancer() {
    if (!choix.consentement) {  // rien ne part vers l'IA sans l'accord de l'étudiant
      setErreurs({ consentement_ia: MESSAGE_ACCORD }); return
    }
    setEnvoi(true); setAlerte(''); setErreurs({})
    try {
      await enregistrerStyle(code, {
        template: choix.template, palette: choix.palette, nb_diapos: choix.nb, consentement_ia: true,
      })
      naviguer('/creer/analyse')
    } catch (e) {
      if (e instanceof ErreursChamps) {
        const { corps, ...champs } = e.erreurs
        setErreurs(champs)
        if (corps) setAlerte(corps)
      } else if (e instanceof CommandeIntrouvable) naviguer('/creer', { replace: true })
      else setAlerte(e instanceof CommandeFermee || e instanceof HorsLigne || e instanceof ErreurEnvoi ? e.message : MESSAGE_SERVEUR)
      setEnvoi(false)
    }
  }

  const erreur = nom => erreurs[nom] && <div className="indic" id={`${IDS[nom]}-msg`}><span>{erreurs[nom]}</span></div>
  const nomTemplate = TEMPLATES.find(t => t.id === choix.template)?.nom ?? null
  const fiche = {
    nom: commande?.nom_fichier ?? null, pages: commande?.pages ?? null, prix: commande?.prix ?? null, code,
    type: TYPES_DOCUMENT.find(([v]) => v === infos?.type_document)?.[1] ?? null, template: nomTemplate, diapos: choix.nb,
  }

  return (
    <section className="ecran actif" aria-labelledby="t-style">
      <div className="grille avec-fiche">
        <form onSubmit={e => { e.preventDefault(); lancer() }} noValidate>
          <h1 className="titre-ecran anton" id="t-style">Choisis ton style</h1>
          <p className="chapo">Chaque template est un vrai PowerPoint modifiable, avec Morph et des objets 3D. Tu pourras tout changer dans ton fichier.</p>

          <fieldset className={`groupe${erreurs.template ? ' faux' : ''}`}>
            <legend>Template</legend>
            <div className="modeles" id="modeles" tabIndex={-1} aria-describedby={erreurs.template ? 'modeles-msg' : undefined}>
              {TEMPLATES.map(t => (
                <button key={t.id} type="button" className="modele" disabled={!t.pret}
                  aria-pressed={choix.template === t.id} onClick={() => changer({ template: t.id })}>
                  <img src={t.image} alt={`Diapo du template ${t.nom}`} />
                  <b>{t.nom}</b><span>{t.texte}</span>
                  {!t.pret && <em className="bientot">Bientôt</em>}
                </button>
              ))}
            </div>
            {erreur('template')}
          </fieldset>

          <fieldset className={`groupe${erreurs.palette ? ' faux' : ''}`}>
            <legend>Couleurs</legend>
            <p className="pourquoi">Trois couleurs au maximum, choisies pour rester lisibles au vidéoprojecteur.</p>
            <div className="palettes" id="palettes" tabIndex={-1}>
              {PALETTES.map(p => (
                <button key={p.id} type="button" className="palette" aria-pressed={choix.palette === p.id}
                  onClick={() => changer({ palette: p.id })}>
                  <i aria-hidden="true">{p.couleurs.map(c => <em key={c} style={{ background: c }} />)}</i>{p.nom}
                </button>
              ))}
            </div>
            {erreur('palette')}
          </fieldset>

          <fieldset className={`groupe${erreurs.nb_diapos ? ' faux' : ''}`}>
            <legend>Nombre de diapos</legend>
            <p className="pourquoi">Pour {duree} minutes, on conseille environ {conseil} diapos. Si ton document ne suffit pas, on te le dira au lieu de remplir.</p>
            <div className="curseur">
              <input type="range" min={DIAPOS_MIN} max={DIAPOS_MAX} value={choix.nb} id="nb" aria-label="Nombre de diapos"
                aria-describedby={erreurs.nb_diapos ? 'nb-msg' : undefined}
                onChange={e => changer({ nb: Number(e.target.value), nbTouche: true })} />
              <output htmlFor="nb">{choix.nb}</output>
            </div>
            {erreur('nb_diapos')}
          </fieldset>

          <div className={`accord${erreurs.consentement_ia ? ' faux' : ''}`}>
            <label>
              <input type="checkbox" id="consentement" checked={choix.consentement}
                aria-invalid={erreurs.consentement_ia ? 'true' : undefined}
                aria-describedby={erreurs.consentement_ia ? 'consentement-msg' : undefined}
                onChange={e => changer({ consentement: e.target.checked })} />
              <span>{ACCORD}</span>
            </label>
            {erreur('consentement_ia')}
          </div>

          {alerte && <div className="alerte erreur" role="alert"><span className="ico">!</span><div>{alerte}</div></div>}

          <div className="actions">
            <button type="submit" className="bouton" disabled={envoi}>Lancer l'analyse</button>
            <button type="button" className="retour" onClick={() => naviguer('/creer/informations')}>Retour</button>
          </div>
        </form>
        <Fiche {...fiche} />
      </div>
      <BarreFiche {...fiche} />
    </section>
  )
}
