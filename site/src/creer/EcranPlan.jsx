// Écran 5 « Vérifie ton plan » : l'étudiant relit et modifie ses diapos (maquette, section e-plan).
// Le serveur refait tous les contrôles : longueurs, nombre d'éléments, et chaque chiffre doit venir
// des pages de la diapo. Une ancienne version est refusée : deux onglets ne s'écrasent pas.
import { useEffect, useState } from 'react'
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router-dom'
import EditeurDiapo, { NOMS_FORMES } from './EditeurDiapo.jsx'
import {
  CommandeFermee, CommandeIntrouvable, ErreursChamps, MESSAGE_SERVEUR, enregistrerConclusion, enregistrerDiapo,
  enregistrerNotesFixes, enregistrerPartie, lireFormes, lirePlan, ordonnerPlan, revenirPlan, rouvrirPlan,
  supprimerDiapo, validerPlan,
} from './api.js'

const pluriel = (n, mot) => `${n} ${mot}${n > 1 ? 's' : ''}`
const copier = v => JSON.parse(JSON.stringify(v))

// Les valeurs d'un graphique restent du texte pendant la saisie (« 12. ») : converties à l'envoi.
function versServeur(diapo) {
  if (diapo.type !== 'graphique' || !Array.isArray(diapo.valeurs)) return diapo
  return { ...diapo, valeurs: diapo.valeurs.map(v => {
    if (typeof v !== 'string') return v
    const brut = v.trim().replace(',', '.')
    return brut !== '' && !Number.isNaN(Number(brut)) ? Number(brut) : v
  }) }
}

export default function EcranPlan() {
  const code = sessionStorage.getItem('axi_commande')
  if (!code) return <Navigate to="/creer" replace />
  return <Plan code={code} />
}

// Ce que l'éditeur de droite montre : une diapo, une partie, une note fixe ou la conclusion.
function brouillonDe(plan, choix) {
  if (!plan || !choix) return null
  if (choix.startsWith('partie:')) {
    const k = Number(choix.slice(7))
    const p = plan.parties[k - 1]
    return p && { titre: p.titre, accroche: p.accroche ?? '', note: plan.notes_fixes?.intercalaires?.[k - 1] ?? '' }
  }
  if (choix.startsWith('fixe:')) return { notes: plan.notes_fixes?.[choix.slice(5)] ?? '' }
  if (choix === 'conclusion') return copier({ phrase: '', bilan: [], perspectives: [], notes: '', ...plan.conclusion })
  const d = plan.parties.flatMap(p => p.diapos).find(x => x.id === choix)
  return d ? copier(d) : null
}

function Plan({ code }) {
  const naviguer = useNavigate()
  const [parametres] = useSearchParams()
  const demandee = parametres.get('diapo')  // l'aperçu renvoie ici sur l'élément trop long
  const [plan, setPlan] = useState(null)
  const [formes, setFormes] = useState(null)
  const [fermee, setFermee] = useState('')
  const [choix, setChoix] = useState(null)
  const [brouillon, setBrouillon] = useState(null)
  const [modifie, setModifie] = useState(false)
  const [erreurs, setErreurs] = useState({})
  const [message, setMessage] = useState('')
  const [alerte, setAlerte] = useState('')
  const [attente, setAttente] = useState(null)
  const [confirmer, setConfirmer] = useState('')
  const [envoi, setEnvoi] = useState(false)

  async function charger() {
    try {
      const [p, f] = await Promise.all([lirePlan(code), lireFormes()])
      setFormes(f)
      montrer(p, null)
    } catch (e) {
      if (e instanceof CommandeIntrouvable) naviguer('/creer', { replace: true })
      else if (e instanceof CommandeFermee) setFermee(e.message)
      else setAlerte(e.message || MESSAGE_SERVEUR)
    }
  }

  useEffect(() => { charger() }, [code]) // eslint-disable-line react-hooks/exhaustive-deps

  // Nouveau plan reçu : on garde la sélection si elle existe encore, et le brouillon s'il est modifié.
  function montrer(p, garder) {
    setPlan(p)
    const premier = p.parties[0]?.diapos[0]?.id ?? null
    const voulu = garder ?? choix ?? demandee ?? premier
    const valide = brouillonDe(p, voulu) ? voulu : premier
    setChoix(valide)
    if (garder || valide !== choix || !modifie) {
      setBrouillon(brouillonDe(p, valide))
      setModifie(false)
      setErreurs({})
    }
  }

  async function agir(appel, succes, garder) {
    setEnvoi(true); setAlerte(''); setMessage('')
    try {
      const p = await appel()
      montrer(p, garder)
      setMessage(succes)
      return true
    } catch (e) {
      if (e instanceof ErreursChamps) setErreurs(e.erreurs)
      else if (e instanceof CommandeIntrouvable) naviguer('/creer', { replace: true })
      else setAlerte(e.message || MESSAGE_SERVEUR)
      return false
    } finally {
      setEnvoi(false)
    }
  }

  function choisir(cle) {
    if (cle === choix) return
    if (modifie) { setAttente(cle); return }
    setChoix(cle); setBrouillon(brouillonDe(plan, cle)); setErreurs({}); setConfirmer(''); setMessage('')
  }

  function abandonner() {
    const cle = attente
    setAttente(null); setModifie(false); setErreurs({}); setConfirmer('')
    setChoix(cle); setBrouillon(brouillonDe(plan, cle))
  }

  async function enregistrer() {
    const v = plan.version
    let ok
    if (choix.startsWith('partie:')) {
      const k = Number(choix.slice(7))
      ok = await agir(async () => {
        let p = await enregistrerPartie(code, k, v, { titre: brouillon.titre, accroche: brouillon.accroche })
        const notes = copier(p.notes_fixes)
        if ((notes.intercalaires?.[k - 1] ?? '') !== brouillon.note) {
          notes.intercalaires = p.parties.map((_, i) => (i === k - 1 ? brouillon.note : notes.intercalaires?.[i] ?? ''))
          try {
            p = await enregistrerNotesFixes(code, p.version, notes)
          } catch (e) {
            setPlan(p) // la partie est enregistrée : la version suit, le brouillon reste pour corriger la note
            throw e
          }
        }
        return p
      }, 'Partie enregistrée.', choix)
    } else if (choix.startsWith('fixe:')) {
      const notes = { ...copier(plan.notes_fixes), [choix.slice(5)]: brouillon.notes }
      ok = await agir(() => enregistrerNotesFixes(code, v, notes), 'Notes enregistrées.', choix)
    } else if (choix === 'conclusion') {
      ok = await agir(() => enregistrerConclusion(code, v, brouillon), 'Conclusion enregistrée.', choix)
    } else {
      ok = await agir(() => enregistrerDiapo(code, choix, v, versServeur(brouillon)), 'Diapo enregistrée.', choix)
    }
    if (ok && attente) { const cle = attente; setAttente(null); setChoix(cle); setBrouillon(null) }
    return ok
  }

  useEffect(() => { if (plan && choix && brouillon === null) setBrouillon(brouillonDe(plan, choix)) }, [plan, choix, brouillon])

  function deplacer(k, j, sens) {
    const parties = plan.parties.map(p => p.diapos.map(d => d.id))
    const ids = parties[k]
    ;[ids[j], ids[j + sens]] = [ids[j + sens], ids[j]]
    agir(() => ordonnerPlan(code, plan.version, parties), 'Ordre enregistré.')
  }

  function deposer(k, depart, arrivee) {
    if (depart == null || depart === arrivee) return
    const parties = plan.parties.map(p => p.diapos.map(d => d.id))
    const [id] = parties[k].splice(depart, 1)
    parties[k].splice(arrivee, 0, id)
    agir(() => ordonnerPlan(code, plan.version, parties), 'Ordre enregistré.')
  }

  if (fermee) {
    return (
      <Cadre>
        <div className="alerte info" role="status"><span className="ico">i</span><div>{fermee}</div></div>
        <div className="actions"><Link className="bouton petit" to="/creer/analyse">Voir mon analyse</Link></div>
      </Cadre>
    )
  }
  if (!plan || !formes) {
    return <Cadre>{alerte ? <div className="alerte erreur" role="alert"><span className="ico">!</span><div>{alerte}</div></div> : <p>Chargement…</p>}</Cadre>
  }

  const bloquees = plan.parties.flatMap(p => p.diapos).filter(d => d.bloquee)
  const aRaccourcir = plan.parties.filter(p => p.bloquee).length + (plan.conclusion?.bloquee ? 1 : 0)
  const bloque = bloquees.length + aRaccourcir > 0
  const manquantes = plan.alertes.filter(a => a.type === 'manquante')
  const generales = plan.alertes.filter(a => a.diapo === null)
  const deLaDiapo = plan.alertes.filter(a => a.diapo === choix)
  const kChoisi = plan.parties.findIndex(p => p.diapos.some(d => d.id === choix))
  const diapoChoisie = kChoisi >= 0 ? plan.parties[kChoisi].diapos.find(d => d.id === choix) : null

  return (
    <Cadre>
      <div className="plan-tete">
        <span className="etiquette">{pluriel(plan.nb_diapos, 'diapo')}</span>
        {bloquees.length === 0
          ? <span className="etiquette vert">Tous les chiffres retrouvés dans ton document</span>
          : <span className="etiquette rouge">{pluriel(bloquees.length, 'diapo')} à vérifier</span>}
        {manquantes.length > 0 && <span className="etiquette rouge">{pluriel(manquantes.length, 'partie')} introuvable{manquantes.length > 1 ? 's' : ''}</span>}
      </div>
      {generales.length > 0 && (
        <ul className="alertes-plan">{generales.map(a => <li key={a.message}>{a.message}{a.type === 'manquante' && ' On ne l’invente pas.'}</li>)}</ul>
      )}
      {alerte && (
        <div className="alerte erreur" role="alert"><span className="ico">!</span><div>{alerte}
          <div><button type="button" className="lien" onClick={() => { setAlerte(''); setModifie(false); charger() }}>Recharger le plan</button></div></div></div>
      )}
      <p className="message-ok" role="status">{message}</p>

      <div className="plan-cols">
        <div className="plan-liste">
          <div className="partie">
            <h3>Ouverture<small>diapos fixes</small></h3>
            <Ligne titre={`Couverture : ${plan.fixes.couverture}`} info="notes modifiables" actif={choix === 'fixe:couverture'} onClick={() => choisir('fixe:couverture')} />
            <Ligne titre="Sommaire" info="notes modifiables" actif={choix === 'fixe:sommaire'} onClick={() => choisir('fixe:sommaire')} />
          </div>
          {plan.parties.map((p, k) => (
            <div className="partie" key={k}>
              <h3>{p.titre}<small>{pluriel(p.diapos.length, 'diapo')}</small></h3>
              <Ligne titre="Titre et accroche de la partie" info="intercalaire" bloquee={p.bloquee} actif={choix === `partie:${k + 1}`} onClick={() => choisir(`partie:${k + 1}`)} />
              {p.diapos.map((d, j) => (
                <div key={d.id} className={`diapo-rang${d.bloquee ? ' bloquee' : ''}`} draggable={!plan.valide}
                  onDragStart={e => e.dataTransfer?.setData('text/plain', String(j))}
                  onDragOver={e => e.preventDefault()}
                  onDrop={e => { e.preventDefault(); deposer(k, Number(e.dataTransfer?.getData('text/plain')), j) }}>
                  <span className="poignee" aria-hidden="true">⋮⋮</span>
                  <button type="button" className="diapo-ligne" aria-current={choix === d.id} onClick={() => choisir(d.id)}>
                    <span className="t">{d.titre || NOMS_FORMES[d.type]}</span>
                    <span className="m"><span className="etiquette">{NOMS_FORMES[d.type] ?? d.type}</span>
                      {d.source && <span className="etiquette">{d.source}</span>}
                      {d.bloquee && <span className="etiquette rouge">à vérifier</span>}</span>
                  </button>
                  {!plan.valide && (
                    <span className="deplacer">
                      {j > 0 && <button type="button" className="lien" disabled={envoi} onClick={() => deplacer(k, j, -1)}
                        aria-label={`Monter « ${d.titre || NOMS_FORMES[d.type]} »`}>↑</button>}
                      {j < p.diapos.length - 1 && <button type="button" className="lien" disabled={envoi} onClick={() => deplacer(k, j, 1)}
                        aria-label={`Descendre « ${d.titre || NOMS_FORMES[d.type]} »`}>↓</button>}
                    </span>
                  )}
                </div>
              ))}
            </div>
          ))}
          <div className="partie">
            <h3>Fin<small>diapos fixes</small></h3>
            {plan.fixes.conclusion && <Ligne titre="Conclusion" info="phrase, bilan, perspectives" bloquee={plan.conclusion?.bloquee} actif={choix === 'conclusion'} onClick={() => choisir('conclusion')} />}
            <Ligne titre="Remerciement" info="automatique" />
          </div>
        </div>

        <div className="detail">
          {plan.valide ? (
            <div className="alerte ok" role="status"><span className="ico">✓</span><div><b>Ton plan est validé.</b>
              Tu peux encore le modifier tant que tu n’as pas payé.
              <div className="actions"><button type="button" className="bouton petit" onClick={() => naviguer('/creer/apercu')}>Voir l’aperçu</button>
                <button type="button" className="bouton clair petit" disabled={envoi}
                  onClick={() => agir(() => rouvrirPlan(code), 'Plan rouvert.')}>Modifier mon plan</button></div></div></div>
          ) : brouillon && (
            <>
              {attente && (
                <div className="alerte info" role="alertdialog" aria-label="Changements non enregistrés"><span className="ico">i</span><div>
                  <b>Tu as des changements non enregistrés.</b>
                  <div className="choix"><button type="button" className="bouton petit" disabled={envoi} onClick={enregistrer}>Enregistrer et continuer</button>
                    <button type="button" className="bouton clair petit" onClick={abandonner}>Abandonner</button></div></div></div>
              )}
              {deLaDiapo.map(a => <div key={a.message} className="alerte erreur"><span className="ico">!</span><div>{a.message}</div></div>)}
              <Edition choix={choix} brouillon={brouillon} formes={formes} code={code} erreurs={erreurs}
                images={kChoisi >= 0 ? plan.parties[kChoisi].images : []} nbParties={plan.parties.length}
                onChange={b => { setBrouillon(b); setModifie(true) }} />
              {erreurs.chiffres && <div className="alerte erreur" role="alert"><span className="ico">!</span><div>{erreurs.chiffres}</div></div>}
              {Object.entries(erreurs).filter(([k]) => ['type', 'diapo', 'version', 'ordre', 'intercalaires'].includes(k))
                .map(([k, m]) => <div key={k} className="alerte erreur" role="alert"><span className="ico">!</span><div>{m}</div></div>)}
              {diapoChoisie?.source && <div className="source">D’où ça vient : {diapoChoisie.source} de ton document</div>}
              <div className="actions">
                <button type="button" className="bouton petit" disabled={envoi || !modifie} onClick={enregistrer}>Enregistrer</button>
                {diapoChoisie && (confirmer === choix ? (
                  <span className="confirmer" role="alertdialog" aria-label="Supprimer cette diapo">Supprimer cette diapo ? Elle ne sera pas dans ta soutenance.
                    <button type="button" className="bouton noir petit" disabled={envoi}
                      onClick={() => { setConfirmer(''); agir(() => supprimerDiapo(code, choix, plan.version), 'Diapo supprimée.') }}>Oui, supprimer</button>
                    <button type="button" className="lien" onClick={() => setConfirmer('')}>Annuler</button></span>
                ) : (
                  <button type="button" className="bouton clair petit" onClick={() => setConfirmer(choix)}>Supprimer cette diapo</button>
                ))}
              </div>
            </>
          )}
        </div>
      </div>

      {!plan.valide && (
        <>
          {bloque && <p className="indic-blocage">Corrige ou supprime les diapos en rouge avant de valider.</p>}
          <div className="actions">
            <button type="button" className="bouton" disabled={envoi || bloque || modifie}
              onClick={async () => { if (await agir(() => validerPlan(code, plan.version), 'Plan validé.')) naviguer('/creer/apercu') }}>Valider et voir l’aperçu</button>
            {confirmer === 'revenir' ? (
              <span className="confirmer" role="alertdialog" aria-label="Revenir à la proposition">Tous tes changements seront perdus.
                <button type="button" className="bouton noir petit" disabled={envoi}
                  onClick={() => { setConfirmer(''); agir(() => revenirPlan(code, plan.version), 'Retour à la proposition.') }}>Oui, revenir</button>
                <button type="button" className="lien" onClick={() => setConfirmer('')}>Annuler</button></span>
            ) : <button type="button" className="retour" onClick={() => setConfirmer('revenir')}>Revenir à la proposition</button>}
          </div>
        </>
      )}
    </Cadre>
  )
}

function Cadre({ children }) {
  return (
    <section className="ecran actif ecran-plan" aria-labelledby="t-plan">
      <div className="grille">
        <div>
          <h1 className="titre-ecran anton" id="t-plan">Vérifie ton plan</h1>
          <p className="chapo">Chaque diapo montre la page d’où elle vient. Modifie, supprime, déplace ou change une image : rien n’est fabriqué tant que tu n’as pas validé.</p>
          {children}
        </div>
      </div>
    </section>
  )
}

function Ligne({ titre, info, actif, onClick, bloquee }) {
  const contenu = <><span className="t">{titre}</span><span className="m"><span className="etiquette">{info}</span>
    {bloquee && <span className="etiquette rouge">à raccourcir</span>}</span></>
  return (
    <div className={`diapo-rang fixe${bloquee ? ' bloquee' : ''}`}>
      <span className="poignee" aria-hidden="true" />
      {onClick ? <button type="button" className="diapo-ligne" aria-current={Boolean(actif)} onClick={onClick}>{contenu}</button>
        : <div className="diapo-ligne">{contenu}</div>}
    </div>
  )
}

const LIM = { titre: 70, accroche: 120, notes: 1500, phrase: 150, point: 80 }

function Champ({ id, label, valeur, limite, onChange, erreur, long }) {
  const Balise = long ? 'textarea' : 'input'
  return (
    <div className={`champ${erreur ? ' faux' : ''}`}>
      <label htmlFor={id}>{label}</label>
      <Balise id={id} value={valeur ?? ''} rows={long ? 3 : undefined} onChange={e => onChange(e.target.value)} />
      <div className="indic"><span /><span>{(valeur ?? '').length} / {limite}</span></div>
      {erreur && <div className="erreur-champ" role="alert">{erreur}</div>}
    </div>
  )
}

function Points({ cle, titre, valeurs, erreurs, onChange }) {
  return (
    <fieldset className="liste-champs">
      <legend>{titre} <small>jusqu’à 4</small></legend>
      {valeurs.map((v, i) => <Champ key={i} id={`${cle}-${i}`} label={`${titre} ${i + 1}`} valeur={v} limite={LIM.point}
        erreur={erreurs[`${cle}.${i}`]} onChange={x => onChange(valeurs.map((y, j) => (j === i ? x : y)))} />)}
      <div className="liste-actions">
        {valeurs.length < 4 && <button type="button" className="lien" onClick={() => onChange([...valeurs, ''])}>Ajouter</button>}
        {valeurs.length > 0 && <button type="button" className="lien" onClick={() => onChange(valeurs.slice(0, -1))}>Retirer le dernier</button>}
      </div>
      {erreurs[cle] && <div className="erreur-champ" role="alert">{erreurs[cle]}</div>}
    </fieldset>
  )
}

function Edition({ choix, brouillon, formes, code, erreurs, images, onChange }) {
  const poser = (cle, v) => onChange({ ...brouillon, [cle]: v })
  if (choix.startsWith('partie:')) {
    return (
      <div className="champs">
        <Champ id="p-titre" label="Titre de la partie" valeur={brouillon.titre} limite={LIM.titre} erreur={erreurs.titre} onChange={v => poser('titre', v)} />
        <Champ id="p-accroche" label="Accroche de l’intercalaire" valeur={brouillon.accroche} limite={LIM.accroche} erreur={erreurs.accroche} onChange={v => poser('accroche', v)} />
        <Champ id="p-note" label="Tes notes d’orateur pour l’intercalaire" long valeur={brouillon.note} limite={LIM.notes} erreur={erreurs[`intercalaires.${Number(choix.slice(7)) - 1}`]} onChange={v => poser('note', v)} />
      </div>
    )
  }
  if (choix.startsWith('fixe:')) {
    return <div className="champs"><Champ id="f-notes" label="Tes notes d’orateur" long valeur={brouillon.notes} limite={LIM.notes}
      erreur={erreurs[choix.slice(5)]} onChange={v => poser('notes', v)} /></div>
  }
  if (choix === 'conclusion') {
    return (
      <div className="champs">
        <Champ id="c-phrase" label="Phrase finale" valeur={brouillon.phrase} limite={LIM.phrase} erreur={erreurs.phrase} onChange={v => poser('phrase', v)} />
        <Points cle="bilan" titre="Bilan" valeurs={brouillon.bilan ?? []} erreurs={erreurs} onChange={v => poser('bilan', v)} />
        <Points cle="perspectives" titre="Perspective" valeurs={brouillon.perspectives ?? []} erreurs={erreurs} onChange={v => poser('perspectives', v)} />
        <Champ id="c-notes" label="Tes notes d’orateur" long valeur={brouillon.notes} limite={LIM.notes} erreur={erreurs.notes} onChange={v => poser('notes', v)} />
      </div>
    )
  }
  return <EditeurDiapo diapo={brouillon} formes={formes} code={code} images={images} erreurs={erreurs} onChange={onChange} />
}
