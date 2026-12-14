// Écran 6 « Ton aperçu » : la fabrication avance, puis les diapos filigranées s'affichent.
// Le site redemande l'état toutes les 3 secondes ; seuls les boutons envoient une demande au serveur.
import { useEffect, useRef, useState } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import {
  CommandeFermee, CommandeIntrouvable, HorsLigne, MESSAGE_SERVEUR, autreVersion, lireApercu, modifierPlan, reessayerApercu,
} from './api.js'

export const INTERVALLE = 3000
const WHATSAPP = 'https://wa.me/2250767998373'

export default function EcranApercu() {
  const code = sessionStorage.getItem('axi_commande')
  if (!code) return <Navigate to="/creer" replace />
  return <Apercu code={code} />
}

function Apercu({ code }) {
  const naviguer = useNavigate()
  const [etat, setEtat] = useState(null)
  const [horsLigne, setHorsLigne] = useState(false)
  const [alerte, setAlerte] = useState('')
  const [envoi, setEnvoi] = useState(false)
  const [grand, setGrand] = useState(null)  // index de la diapo ouverte en grand
  const relancer = useRef(() => {})

  useEffect(() => {
    let fini = false
    let minuteur
    function suivre(r) {
      setEtat(r); setHorsLigne(false)
      if (r.etat === 'trop_long') { naviguer(`/creer/plan?diapo=${encodeURIComponent(r.diapo ?? '')}`, { replace: true }); return false }
      if (r.etat === 'plan') { naviguer('/creer/plan', { replace: true }); return false }
      return r.etat === 'en_cours'
    }
    async function lire() {
      clearTimeout(minuteur)
      let encore = true
      try {
        const r = await lireApercu(code)
        if (fini) return
        encore = suivre(r)
      } catch (e) {
        if (fini) return
        if (e instanceof CommandeIntrouvable) { naviguer('/creer', { replace: true }); return }
        setHorsLigne(e instanceof HorsLigne)
      }
      if (!fini && encore) minuteur = setTimeout(lire, INTERVALLE)
    }
    relancer.current = r => { if (suivre(r)) minuteur = setTimeout(lire, INTERVALLE) }
    lire()
    return () => { fini = true; clearTimeout(minuteur) }
  }, [code, naviguer])

  async function agir(action, apres) {
    setEnvoi(true); setAlerte('')
    try {
      const r = await action(code)
      if (apres) { apres(); return }
      relancer.current(r)
    } catch (e) {
      if (e instanceof CommandeIntrouvable) { naviguer('/creer', { replace: true }); return }
      setAlerte(e instanceof CommandeFermee || e instanceof HorsLigne ? e.message : MESSAGE_SERVEUR)
    } finally {
      setEnvoi(false)
    }
  }

  let corps
  if (!etat) corps = horsLigne ? null : <p className="chapo" role="status">Chargement…</p>
  else if (etat.etat === 'en_cours') {
    corps = (
      <ol className="suite" role="status" aria-live="polite">
        {etat.etapes.map((e, i) => (
          <li key={e.nom} className={e.statut}>
            <span className="pastille">{e.statut === 'cours' ? '' : i + 1}</span>
            <b>{e.nom === 'Images' && etat.total ? `Images ${etat.fait} / ${etat.total}` : e.nom}</b>
            {e.statut === 'cours' && etat.total ? <div className="jauge"><i style={{ width: `${Math.round(100 * etat.fait / etat.total)}%` }} /></div> : null}
          </li>
        ))}
      </ol>
    )
  } else if (etat.etat === 'echec') {
    corps = (
      <>
        <div className="alerte erreur" role="alert"><span className="ico">!</span><div><b>{etat.message}</b>
          Tu n'as rien payé. Si ça recommence, écris-nous sur <a href={WHATSAPP} target="_blank" rel="noopener">WhatsApp</a> avec ton code {code}.</div></div>
        <div className="actions">
          <button type="button" className="bouton petit" disabled={envoi} onClick={() => agir(reessayerApercu)}>Réessayer</button>
          <button type="button" className="bouton clair petit" disabled={envoi} onClick={() => agir(modifierPlan, () => naviguer('/creer/plan'))}>Modifier mon plan</button>
        </div>
      </>
    )
  } else if (etat.etat === 'pret') {
    const restantes = etat.regenerations_max - etat.regenerations
    corps = (
      <>
        <ul className="vignettes">
          {etat.images.map((im, i) => (
            <li key={im.url}>
              <button type="button" aria-label={`Agrandir la diapo ${im.n}`} onClick={() => setGrand(i)}>
                <img src={im.url} alt={`Diapo ${im.n}`} loading="lazy" width="320" height="180" />
              </button>
            </li>
          ))}
        </ul>
        <p className="chapo">Les transitions s'animent dans PowerPoint : l'aperçu montre chaque diapo à l'arrêt.</p>
        <div className="actions">
          {restantes > 0
            ? <button type="button" className="bouton clair petit" disabled={envoi} onClick={() => agir(autreVersion)}>Générer une autre version ({restantes} restante{restantes > 1 ? 's' : ''})</button>
            : <span className="etiquette">Tu as utilisé tes 2 autres versions.</span>}
          <button type="button" className="bouton clair petit" disabled={envoi} onClick={() => agir(modifierPlan, () => naviguer('/creer/plan'))}>Modifier mon plan</button>
          <span className="etiquette">Paiement : bientôt</span>
        </div>
        {grand !== null && <Agrandie images={etat.images} index={grand} changer={setGrand} />}
      </>
    )
  }

  return (
    <section className="ecran actif" aria-labelledby="t-apercu">
      <div className="grille">
        <div>
          <h1 className="titre-ecran anton" id="t-apercu">Ton aperçu</h1>
          <p className="chapo">Les diapos portent un filigrane jusqu'au paiement.</p>
          {horsLigne ? <div className="alerte info" role="status"><span className="ico">i</span><div><b>Pas de connexion avec le serveur.</b>On réessaie tout seul toutes les 3 secondes.</div></div> : null}
          {alerte ? <div className="alerte erreur" role="alert"><span className="ico">!</span><div>{alerte}</div></div> : null}
          {corps}
        </div>
      </div>
    </section>
  )
}

function Agrandie({ images, index, changer }) {
  const boite = useRef(null)
  useEffect(() => { boite.current?.focus() }, [])
  const aller = pas => changer(Math.min(images.length - 1, Math.max(0, index + pas)))
  function touche(e) {
    if (e.key === 'Escape') changer(null)
    else if (e.key === 'ArrowRight') aller(1)
    else if (e.key === 'ArrowLeft') aller(-1)
  }
  const im = images[index]
  return (
    <div className="agrandie" role="dialog" aria-modal="true" aria-label={`Diapo ${im.n}`} tabIndex={-1} ref={boite} onKeyDown={touche}>
      <img src={im.url} alt={`Diapo ${im.n}`} />
      <div className="agrandie-barre">
        <button type="button" className="bouton clair petit" onClick={() => aller(-1)} disabled={index === 0} aria-label="Diapo précédente">‹</button>
        <span>{index + 1} / {images.length}</span>
        <button type="button" className="bouton clair petit" onClick={() => aller(1)} disabled={index === images.length - 1} aria-label="Diapo suivante">›</button>
        <button type="button" className="bouton petit" onClick={() => changer(null)}>Fermer</button>
      </div>
    </div>
  )
}
