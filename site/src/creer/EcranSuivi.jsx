// Écran Suivi : l'étudiant revient avec son code de suivi et son numéro WhatsApp, et reprend là où il en était.
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { retrouverCommande } from './api.js'

const VIDE = 'Écris ton code de suivi et ton numéro WhatsApp.'

export default function EcranSuivi() {
  const naviguer = useNavigate()
  const [code, setCode] = useState('')
  const [whatsapp, setWhatsapp] = useState('')
  const [erreur, setErreur] = useState(null)
  const [envoi, setEnvoi] = useState(false)

  async function retrouver() {
    if (!code.trim() || !whatsapp.trim()) { setErreur(VIDE); return }
    setEnvoi(true); setErreur(null)
    try {
      const r = await retrouverCommande(code, whatsapp)
      sessionStorage.setItem('axi_commande', r.code)
      naviguer(`/creer/${r.ecran}`)
    } catch (e) {
      setErreur(e.message); setEnvoi(false)
    }
  }

  return (
    <section className="ecran actif" aria-labelledby="t-suivi">
      <div className="grille">
        <form onSubmit={e => { e.preventDefault(); retrouver() }} noValidate>
          <h1 className="titre-ecran anton" id="t-suivi">Retrouver ma commande</h1>
          <p className="chapo">Ton code de suivi est affiché pendant l’analyse. Il marche 7 jours, avec le numéro WhatsApp que tu as donné.</p>
          <div className="champs">
            <div className={`champ${erreur ? ' faux' : ''}`}>
              <label htmlFor="suivi-code">Code de suivi</label>
              <input id="suivi-code" autoComplete="off" autoCapitalize="characters" spellCheck={false}
                placeholder="AXI-XXXX-XXXX-XXXX" value={code} onChange={e => setCode(e.target.value)}
                aria-invalid={erreur ? 'true' : undefined} aria-describedby="suivi-msg" />
            </div>
            <div className={`champ${erreur ? ' faux' : ''}`}>
              <label htmlFor="suivi-wa">Numéro WhatsApp</label>
              <input id="suivi-wa" inputMode="tel" autoComplete="tel" placeholder="07 00 00 00 00" value={whatsapp}
                onChange={e => setWhatsapp(e.target.value)} aria-invalid={erreur ? 'true' : undefined}
                aria-describedby="suivi-msg" />
            </div>
          </div>
          <div className="indic" id="suivi-msg" role="alert">{erreur && <span>{erreur}</span>}</div>
          <button type="submit" className="bouton" disabled={envoi}>Retrouver ma commande</button>
        </form>
      </div>
    </section>
  )
}
