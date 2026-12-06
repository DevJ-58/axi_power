// Écran 1 « Ton document » : dépôt du fichier, lecture par le serveur, puis pages et prix (ou le refus).
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { CommandeIntrouvable, ErreurEnvoi, HorsLigne, MESSAGE_SERVEUR, TAILLE_MAX, envoyerDocument, lireEnvoi, messageTaille } from './api.js'
import { BarreFiche, Fiche } from './Fiche.jsx'
import { fcfa, mo } from './format.js'

const CLE = 'axi_commande'           // le code reste dans l'onglet : un rafraîchissement ne perd pas l'envoi
const INTERVALLE = 1500              // ms entre deux questions au serveur pendant la lecture
const DELAI_MAX = 3 * 60 * 1000
const MESSAGE_DELAI = 'La lecture prend plus de temps que prévu. Réessaie dans quelques minutes.'

// Seuls nos propres messages s'affichent : jamais le texte d'une erreur technique.
const messageDe = e => (e instanceof ErreurEnvoi || e instanceof HorsLigne ? e.message : MESSAGE_SERVEUR)
const extension = nom => (nom?.split('.').pop() ?? '').toUpperCase().slice(0, 4)

export default function EcranEnvoi() {
  const naviguer = useNavigate()
  const [code, setCode] = useState(() => sessionStorage.getItem(CLE))
  // vide | envoi | lecture | pret | refuse | echec | erreur (hors ligne, délai dépassé, souci du serveur)
  const [etat, setEtat] = useState(() => (code ? 'lecture' : 'vide'))
  const [infos, setInfos] = useState(null)
  const [message, setMessage] = useState('')
  const [survol, setSurvol] = useState(false)
  const [relance, setRelance] = useState(0)

  function oublier() {
    sessionStorage.removeItem(CLE)
    setCode(null); setInfos(null); setMessage(''); setEtat('vide')
  }

  async function envoyer(fichier) {
    if (!fichier) return
    setInfos({ nom_fichier: fichier.name, taille: fichier.size })
    if (fichier.size > TAILLE_MAX) { // inutile d'envoyer 300 Mo sur des données mobiles pour se le faire refuser
      setMessage(messageTaille(fichier.size)); setEtat('refuse'); return
    }
    setEtat('envoi')
    try {
      const { code: nouveau } = await envoyerDocument(fichier)
      sessionStorage.setItem(CLE, nouveau)
      setCode(nouveau)
      setEtat('lecture')
    } catch (e) {
      setMessage(messageDe(e))
      setEtat(e instanceof ErreurEnvoi ? 'refuse' : 'erreur')
    }
  }

  // Pendant la lecture, on demande au serveur où il en est, toutes les 1,5 s, pendant 3 minutes au plus.
  useEffect(() => {
    if (etat !== 'lecture' || !code) return
    let fini = false, minuterie
    const debut = Date.now()
    const interroger = async () => {
      try {
        const reponse = await lireEnvoi(code)
        if (fini) return
        setInfos(reponse)
        if (reponse.etat === 'lecture') {
          if (Date.now() - debut >= DELAI_MAX) { setMessage(MESSAGE_DELAI); setEtat('erreur') }
          else minuterie = setTimeout(interroger, INTERVALLE)
          return
        }
        if (reponse.etat !== 'pret') setMessage(reponse.message)
        setEtat(reponse.etat)
      } catch (e) {
        if (fini) return
        if (e instanceof CommandeIntrouvable) oublier()
        else { setMessage(messageDe(e)); setEtat('erreur') }
      }
    }
    interroger()
    return () => { fini = true; clearTimeout(minuterie) }
  }, [etat, code, relance])

  function reessayer() {
    if (!code) return oublier()
    setMessage(''); setEtat('lecture'); setRelance(n => n + 1)
  }

  const nom = infos?.nom_fichier ?? null
  const pret = etat === 'pret'
  const tarifs = pret ? infos.tarifs : []

  return (
    <section className="ecran actif" aria-labelledby="t-envoi">
      <div className="grille avec-fiche">
        <div>
          <h1 className="titre-ecran anton" id="t-envoi">Ton document</h1>
          <p className="chapo">Word ou PDF, <b>25 Mo et 200 pages au maximum</b>. Tu vois le prix avant toute analyse, et tu ne paies qu'après avoir vu tes diapos.</p>

          {etat === 'vide' && (
            <label
              className={`depot${survol ? ' survol' : ''}`}
              onDragOver={e => { e.preventDefault(); setSurvol(true) }}
              onDragLeave={() => setSurvol(false)}
              onDrop={e => { e.preventDefault(); setSurvol(false); envoyer(e.dataTransfer.files[0]) }}
            >
              <div className="feuilles" aria-hidden="true"><i></i><i></i></div>
              <h2>Dépose ton mémoire ici</h2>
              <p>ou touche pour choisir un fichier .docx ou .pdf</p>
              <span className="bouton noir petit">Choisir un fichier</span>
              <input type="file" accept=".docx,.pdf" aria-label="Choisir un fichier Word ou PDF"
                onChange={e => { envoyer(e.target.files[0]); e.target.value = '' }} />
            </label>
          )}

          {(etat === 'envoi' || etat === 'lecture') && (
            <div className="fichier">
              <div className="ext">{extension(nom) || '…'}</div>
              <div><div className="nom">{nom ?? 'Ton document'}</div>
                <div className="meta">{etat === 'envoi' ? 'Envoi du fichier…' : 'Lecture du fichier…'}</div>
                <div className="squelette" style={{ height: '8px', width: '180px', marginTop: '8px' }}></div></div>
            </div>
          )}

          {pret && (
            <>
              <div className="fichier">
                <div className="ext">{extension(nom)}</div>
                <div><div className="nom">{nom}</div><div className="meta">{infos.pages} pages, {mo(infos.taille)} Mo, texte lisible</div></div>
                <button type="button" onClick={oublier}>Changer</button>
              </div>
              <table className="tranches" aria-label="Prix selon le nombre de pages">
                <tbody>
                  {tarifs.map(t => {
                    const ici = infos.pages >= t.pages_min && infos.pages <= t.pages_max
                    return (
                      <tr key={t.pages_min} className={ici ? 'ici' : undefined}>
                        <td>{t.pages_min} à {t.pages_max} pages{ici ? ', ton document' : ''}</td><td>{fcfa(t.prix)} FCFA</td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </>
          )}

          {(etat === 'refuse' || etat === 'echec' || etat === 'erreur') && (
            <>
              <div className="alerte erreur" role="alert"><span className="ico">!</span><div>{message}</div></div>
              <div className="actions">
                {etat === 'erreur' && code && <button type="button" className="bouton noir petit" onClick={reessayer}>Réessayer</button>}
                <button type="button" className={`bouton petit ${etat === 'erreur' && code ? 'clair' : 'noir'}`} onClick={oublier}>Envoyer un autre fichier</button>
              </div>
            </>
          )}

          <div className="actions">
            <button type="button" className="bouton" disabled={!pret} onClick={() => naviguer('/creer/informations')}>Continuer</button>
            <span className="etiquette">Fichier privé, supprimé au bout de 7 jours</span>
          </div>
        </div>
        <Fiche nom={nom} pages={pret ? infos.pages : null} prix={pret ? infos.prix : null} code={code} />
      </div>
      <BarreFiche nom={nom} pages={pret ? infos.pages : null} prix={pret ? infos.prix : null} code={code} />
    </section>
  )
}
