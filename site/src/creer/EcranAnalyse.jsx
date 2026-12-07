// Écran 4 « On lit ton document » : la progression réelle de l'analyse (textes de la maquette).
// Le site redemande l'état au serveur toutes les 3 secondes ; rien n'avance sans travail réel.
import { useEffect, useRef, useState } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import {
  CommandeFermee, CommandeIntrouvable, HorsLigne, MESSAGE_SERVEUR, abandonnerAnalyse, continuerAnalyse, lireAnalyse,
} from './api.js'

export const INTERVALLE = 3000
const WHATSAPP = 'https://wa.me/2250767998373'

export default function EcranAnalyse() {
  const code = sessionStorage.getItem('axi_commande')
  if (!code) return <Navigate to="/creer" replace />
  return <Suivi code={code} />
}

function heure(iso) {
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? null : d.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })
}

function Suivi({ code }) {
  const naviguer = useNavigate()
  const [etat, setEtat] = useState(null)
  const [horsLigne, setHorsLigne] = useState(false)
  const [erreurLecture, setErreurLecture] = useState('')
  const [alerte, setAlerte] = useState('')
  const [envoi, setEnvoi] = useState(false)
  const [copie, setCopie] = useState(false)
  const relire = useRef(() => {})

  useEffect(() => {
    let fini = false
    let minuteur
    async function lire() {
      clearTimeout(minuteur)
      try {
        const r = await lireAnalyse(code)
        if (fini) return
        setEtat(r); setHorsLigne(false); setErreurLecture('')
        if (r.etat === 'non_lancee') { naviguer('/creer/style', { replace: true }); return }
        if (r.etat === 'pret' || r.etat === 'echec' || r.etat === 'trop_pauvre' || r.etat === 'sans_titres') return  // plus rien ne bougera
      } catch (e) {
        if (fini) return
        if (e instanceof CommandeIntrouvable) { naviguer('/creer', { replace: true }); return }
        setHorsLigne(e instanceof HorsLigne)
        setErreurLecture(e instanceof HorsLigne ? '' : e.message || MESSAGE_SERVEUR)  // on réessaie quand même
      }
      if (!fini) minuteur = setTimeout(lire, INTERVALLE)
    }
    relire.current = lire
    lire()
    return () => { fini = true; clearTimeout(minuteur) }
  }, [code, naviguer])

  async function continuer() {
    setEnvoi(true); setAlerte('')
    try {
      await continuerAnalyse(code)
    } catch (e) {
      if (e instanceof CommandeIntrouvable) { naviguer('/creer', { replace: true }); return }
      setAlerte(e instanceof CommandeFermee || e instanceof HorsLigne ? e.message : MESSAGE_SERVEUR)
    }
    setEnvoi(false)
    relire.current()
  }

  async function nouveauDocument() {
    if (etat?.etat === 'ecart') await abandonnerAnalyse(code).catch(() => {})  // ne compte plus dans la limite
    sessionStorage.removeItem('axi_commande')
    naviguer('/creer')
  }

  async function copier() {
    try { await navigator.clipboard?.writeText(code); setCopie(true) } catch { /* l'étudiant peut le recopier */ }
  }

  const grandCode = extra => (
    <div className="grand-code">
      <small>Ton code de suivi</small>
      <b>{code}</b>
      {extra ?? <p>Garde-le avec ton numéro WhatsApp : ils suffisent pour reprendre ta commande.</p>}
      <button type="button" className="bouton petit" style={{ background: '#fff', color: 'var(--noir)' }} onClick={copier}>
        {copie ? 'Code copié' : 'Copier le code'}
      </button>
    </div>
  )

  let corps
  if (!etat) corps = erreurLecture ? null : <p className="chapo" role="status">Chargement…</p>
  else if (etat.etat === 'file') {
    const prochain = heure(etat.prochain_essai)
    corps = (
      <>
        <div className="alerte info"><span className="ico">i</span><div><b>Beaucoup de demandes en ce moment.</b>
          Ta commande est dans la file{prochain ? ` : prochain essai vers ${prochain}` : ''}. Ferme la page si tu veux, ton code te ramène ici et rien n'est perdu.</div></div>
        <div style={{ marginTop: 20 }}>{grandCode(<p>Position dans la file : {etat.position}</p>)}</div>
      </>
    )
  } else if (etat.etat === 'ecart') {
    const { demande, possible } = etat.ecart
    corps = (
      <>
        <div className="alerte erreur" role="alert"><span className="ico">!</span><div><b>Ton document est trop court pour {demande} diapos.</b>
          On y trouve assez de contenu pour {possible} diapos. On ne remplit pas avec des idées qui ne sont pas les tiennes : choisis {possible} diapos, ou complète ton document et renvoie-le.</div></div>
        <div className="actions">
          <button type="button" className="bouton petit" disabled={envoi} onClick={continuer}>Continuer avec {possible} diapos</button>
          <button type="button" className="bouton clair petit" onClick={nouveauDocument}>Envoyer un document complété</button>
        </div>
      </>
    )
  } else if (etat.etat === 'trop_pauvre') {
    corps = (
      <>
        <div className="alerte erreur" role="alert"><span className="ico">!</span><div><b>Ton document n'a pas assez de contenu pour une soutenance.</b>
          On ne remplit pas avec des idées qui ne sont pas les tiennes. Complète ton document et renvoie-le : tu n'as rien payé.</div></div>
        <div className="actions"><button type="button" className="bouton petit" onClick={nouveauDocument}>Envoyer un document complété</button></div>
      </>
    )
  } else if (etat.etat === 'sans_titres') {
    corps = (
      <>
        <div className="alerte erreur" role="alert"><span className="ico">!</span><div><b>On n'a trouvé aucun titre dans ton document.</b>
          Sans titres, on ne peut pas le découper en parties. Mets les titres de tes parties en gras, ou avec le style « Titre 1 » de Word, puis renvoie-le : tu n'as rien payé.</div></div>
        <div className="actions"><button type="button" className="bouton petit" onClick={nouveauDocument}>Envoyer le document corrigé</button></div>
      </>
    )
  } else if (etat.etat === 'echec') {
    corps = (
      <div className="alerte erreur" role="alert"><span className="ico">!</span><div><b>L'analyse n'a pas pu aboutir.</b>
        Tu n'as rien payé. Écris-nous sur <a href={WHATSAPP} target="_blank" rel="noopener">WhatsApp</a> avec ton code {code} : on regarde ton document.</div></div>
    )
  } else {
    const etapes = etat.etapes ?? []
    corps = (
      <>
        <div className="analyse">
          {grandCode()}
          <ol className="suite" aria-live="polite">
            {etapes.map((e, i) => (
              <li key={e.nom} className={e.statut}>
                <span className="pastille">{e.statut === 'cours' ? '' : i + 1}</span><b>{e.nom}</b>
                {e.statut === 'cours' && e.total ? <div className="jauge"><i style={{ width: `${Math.round(100 * e.fait / e.total)}%` }} /></div> : null}
                {e.detail ? <p>{e.detail}</p> : null}
              </li>
            ))}
          </ol>
        </div>
        <div className="actions">
          <button type="button" className="bouton" disabled={etat.etat !== 'pret'} onClick={() => naviguer('/creer/plan')}>Voir mon plan</button>
          {etat.etat === 'pret' ? <span className="etiquette vert">Analyse terminée</span> : null}
        </div>
      </>
    )
  }

  return (
    <section className="ecran actif" aria-labelledby="t-analyse">
      <div className="grille">
        <div>
          <h1 className="titre-ecran anton" id="t-analyse">On lit ton document</h1>
          <p className="chapo">Compte quelques minutes. Tu peux fermer cette page : ton code te ramène ici.</p>
          {horsLigne ? <div className="alerte info" role="status"><span className="ico">i</span><div><b>Pas de connexion avec le serveur.</b>On réessaie tout seul toutes les 3 secondes.</div></div> : null}
          {erreurLecture ? <div className="alerte erreur" role="alert"><span className="ico">!</span><div>{erreurLecture} On réessaie tout seul.</div></div> : null}
          {alerte ? <div className="alerte erreur" role="alert"><span className="ico">!</span><div>{alerte}</div></div> : null}
          {corps}
        </div>
      </div>
    </section>
  )
}
