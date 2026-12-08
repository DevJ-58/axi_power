// Éditeur générique d'une diapo : les champs sont dessinés d'après la description des formes
// envoyée par le serveur (GET /api/formes). Le serveur refait tous les contrôles à l'enregistrement.
import { urlImage } from './api.js'

const NOMS = { puces: 'Puce', valeurs: 'Valeur', etapes: 'Étape', points: 'Point', images: 'Image' }
const SOUS = { titre: 'titre', texte: 'texte', valeur: 'valeur', libelle: 'libellé', points: 'point' }
const CHAMPS = {
  titre: 'Titre de la diapo', notes: 'Tes notes d’orateur', texte: 'Texte', sous_texte: 'Sous-texte',
  serie: 'Nom de la série', forme: 'Forme du graphique', avant: 'Avant', apres: 'Après', chiffre: 'Chiffre mis en avant',
  lignes: 'Tableau', donnees: 'Données du graphique', image: 'Image de ton document', images: 'Images de ton document',
  puces: 'Puces', valeurs: 'Valeurs', etapes: 'Étapes',
}
const FORMES_GRAPHIQUE = { barres: 'Barres', colonnes: 'Colonnes', ligne: 'Ligne', anneau: 'Anneau' }
export const NOMS_FORMES = {
  points_cles: 'Points clés', chiffres_cles: 'Chiffres clés', processus: 'Étapes', cycle: 'Cycle',
  avant_apres: 'Avant / après', question: 'Question', tableau: 'Tableau', graphique: 'Graphique',
  texte_image: 'Texte et image', galerie: 'Galerie',
}

const copier = v => JSON.parse(JSON.stringify(v))

/** Une copie de `objet` où `chemin` (liste de clés) vaut `valeur`. */
export function poser(objet, chemin, valeur) {
  const sortie = copier(objet)
  let ici = sortie
  chemin.slice(0, -1).forEach((cle, i) => {
    if (ici[cle] == null) ici[cle] = typeof chemin[i + 1] === 'number' ? [] : {}
    ici = ici[cle]
  })
  ici[chemin[chemin.length - 1]] = valeur
  return sortie
}

function Erreur({ erreurs, chemin }) {
  return erreurs?.[chemin] ? <div className="erreur-champ" role="alert">{erreurs[chemin]}</div> : null
}

function Texte({ id, label, valeur, limite, onChange, erreurs, chemin, lectureSeule, long }) {
  const v = valeur ?? ''
  const Balise = long || limite > 100 ? 'textarea' : 'input'
  return (
    <div className={`champ${erreurs?.[chemin] ? ' faux' : ''}`}>
      <label htmlFor={id}>{label}{lectureSeule && <small> (vient de ton document)</small>}</label>
      <Balise id={id} value={v} readOnly={lectureSeule} rows={Balise === 'textarea' ? 3 : undefined}
        onChange={e => onChange(e.target.value)} aria-invalid={Boolean(erreurs?.[chemin])} />
      <div className="indic"><span /><span>{v.length} / {limite}</span></div>
      <Erreur erreurs={erreurs} chemin={chemin} />
    </div>
  )
}

function Liste({ titre, n, min, max, ajouter, retirer, chemin, erreurs, children }) {
  return (
    <fieldset className="liste-champs">
      <legend>{titre} <small>de {min} à {max}</small></legend>
      {children}
      <div className="liste-actions">
        {n < max && <button type="button" className="lien" onClick={ajouter}>Ajouter</button>}
        {n > min && <button type="button" className="lien" onClick={retirer}>Retirer le dernier</button>}
      </div>
      <Erreur erreurs={erreurs} chemin={chemin} />
    </fieldset>
  )
}

function Images({ code, images, choisies, max, multiple, onChange }) {
  if (!images.length) return <p className="indic-vide">Aucune image dans cette partie de ton document.</p>
  return (
    <div className="images-doc">
      {images.map(im => {
        const pressee = choisies.includes(im.nom)
        const basculer = () => {
          if (!multiple) return onChange([im.nom])
          if (pressee) return onChange(choisies.filter(n => n !== im.nom))
          if (choisies.length < max) onChange([...choisies, im.nom])
        }
        return (
          <button key={im.nom} type="button" aria-pressed={pressee} onClick={basculer}
            aria-label={`Image page ${im.page}${im.legende ? ` : ${im.legende}` : ''}`}>
            <img src={urlImage(code, im.nom)} alt="" loading="lazy" />
          </button>
        )
      })}
    </div>
  )
}

function Champ({ ch, diapo, prefixe, onChange, erreurs, code, images }) {
  const chemin = [...prefixe, ch.cle]
  const cle = chemin.join('.')
  const id = `c-${chemin.join('-')}`
  const v = chemin.reduce((o, k) => (o == null ? o : o[k]), diapo)
  const label = CHAMPS[ch.cle] ?? ch.cle
  const changer = (c, valeur) => onChange(poser(diapo, c, valeur))
  switch (ch.type) {
    case 'texte':
      return <Texte id={id} label={label} valeur={v} limite={ch.limite} erreurs={erreurs} chemin={cle}
        lectureSeule={ch.modifiable === false} onChange={x => changer(chemin, x)} />
    case 'textes': {
      const liste = v ?? []
      const nom = NOMS[ch.cle] ?? 'Élément'
      return (
        <Liste titre={label} n={liste.length} min={ch.min} max={ch.max} chemin={cle} erreurs={erreurs}
          ajouter={() => changer(chemin, [...liste, ''])} retirer={() => changer(chemin, liste.slice(0, -1))}>
          {liste.map((x, i) => <Texte key={i} id={`${id}-${i}`} label={`${nom} ${i + 1}`} valeur={x} limite={ch.limite}
            erreurs={erreurs} chemin={`${cle}.${i}`} onChange={y => changer([...chemin, i], y)} />)}
        </Liste>
      )
    }
    case 'objets': {
      const liste = v ?? []
      const nom = NOMS[ch.cle] ?? 'Élément'
      const vide = Object.fromEntries(ch.champs.map(s => [s.cle, '']))
      return (
        <Liste titre={label} n={liste.length} min={ch.min} max={ch.max} chemin={cle} erreurs={erreurs}
          ajouter={() => changer(chemin, [...liste, vide])} retirer={() => changer(chemin, liste.slice(0, -1))}>
          {liste.map((x, i) => (
            <div key={i} className="champs deux">
              {ch.champs.map(s => <Texte key={s.cle} id={`${id}-${i}-${s.cle}`} label={`${nom} ${i + 1}, ${SOUS[s.cle] ?? s.cle}`}
                valeur={x?.[s.cle]} limite={s.limite} erreurs={erreurs} chemin={`${cle}.${i}.${s.cle}`}
                onChange={y => changer([...chemin, i, s.cle], y)} />)}
            </div>
          ))}
        </Liste>
      )
    }
    case 'bloc':
      if (v == null && ch.facultatif) {
        return <button type="button" className="lien" onClick={() => changer(chemin, Object.fromEntries(ch.champs.map(s => [s.cle, s.type === 'textes' ? ['', ''] : ''])))}>Ajouter : {label.toLowerCase()}</button>
      }
      return (
        <fieldset className="liste-champs">
          <legend>{label}</legend>
          {ch.champs.map(s => <Champ key={s.cle} ch={s} diapo={diapo} prefixe={chemin} onChange={onChange}
            erreurs={erreurs} code={code} images={images} />)}
          {ch.facultatif && <button type="button" className="lien" onClick={() => {
            const sortie = copier(diapo); delete sortie[ch.cle]; onChange(sortie)
          }}>Retirer : {label.toLowerCase()}</button>}
          <Erreur erreurs={erreurs} chemin={cle} />
        </fieldset>
      )
    case 'choix':
      return (
        <div className="champ">
          <label htmlFor={id}>{label}</label>
          <select id={id} value={v ?? ''} onChange={e => changer(chemin, e.target.value)}>
            {ch.options.map(o => <option key={o} value={o}>{FORMES_GRAPHIQUE[o] ?? o}</option>)}
          </select>
          <Erreur erreurs={erreurs} chemin={cle} />
        </div>
      )
    case 'grille': {
      const lignes = diapo.lignes ?? []
      const largeur = lignes[0]?.length ?? 0
      return (
        <fieldset className="liste-champs">
          <legend>{label} <small>la première rangée est l’en-tête</small></legend>
          <div className="grille-edition" role="group" aria-label="Cellules du tableau">
            <table><tbody>
              {lignes.map((r, i) => (
                <tr key={i}>
                  {r.map((x, j) => <td key={j}><input aria-label={`Rangée ${i + 1}, colonne ${j + 1}`} value={x ?? ''}
                    onChange={e => changer(['lignes', i, j], e.target.value)} /></td>)}
                  <td>{i > 0 && lignes.length > 2 && <button type="button" className="lien"
                    onClick={() => changer(['lignes'], lignes.filter((_, k) => k !== i))}>Retirer la rangée {i + 1}</button>}</td>
                </tr>
              ))}
              <tr>{Array.from({ length: largeur }, (_, j) => <td key={j}>{largeur > 2 && <button type="button" className="lien"
                onClick={() => changer(['lignes'], lignes.map(r => r.filter((_, k) => k !== j)))}>Retirer la colonne {j + 1}</button>}</td>)}</tr>
            </tbody></table>
          </div>
          {Object.keys(erreurs ?? {}).filter(k => k.startsWith('lignes')).map(k => <Erreur key={k} erreurs={erreurs} chemin={k} />)}
        </fieldset>
      )
    }
    case 'graphique': {
      const cats = diapo.categories ?? []
      const vals = diapo.valeurs ?? []
      return (
        <fieldset className="liste-champs">
          <legend>{label}</legend>
          {cats.map((c, i) => (
            <div key={i} className="champs deux">
              <div className="champ"><label htmlFor={`${id}-c${i}`}>Catégorie {i + 1}</label>
                <input id={`${id}-c${i}`} value={c ?? ''} onChange={e => changer(['categories', i], e.target.value)} />
                <Erreur erreurs={erreurs} chemin={`categories.${i}`} /></div>
              <div className="champ"><label htmlFor={`${id}-v${i}`}>Valeur {i + 1}</label>
                <input id={`${id}-v${i}`} inputMode="decimal" value={vals[i] ?? ''} onChange={e => {
                  const brut = e.target.value.replace(',', '.')
                  changer(['valeurs', i], brut.trim() !== '' && !Number.isNaN(Number(brut)) ? Number(brut) : e.target.value)
                }} /></div>
            </div>
          ))}
          {cats.length > 2 && <button type="button" className="lien" onClick={() => onChange({
            ...poser(diapo, ['categories'], cats.slice(0, -1)), valeurs: vals.slice(0, -1) })}>Retirer la dernière rangée</button>}
          <Erreur erreurs={erreurs} chemin="categories" /><Erreur erreurs={erreurs} chemin="valeurs" />
        </fieldset>
      )
    }
    case 'image':
      return (
        <div><span className="etiquette-champ">{label}</span>
          <Images code={code} images={images} choisies={v ? [v] : []} onChange={n => changer(chemin, n[0])} />
          <Erreur erreurs={erreurs} chemin={cle} /></div>
      )
    case 'images':
      return (
        <div><span className="etiquette-champ">{label} <small>de {ch.min} à {ch.max}</small></span>
          <Images code={code} images={images} multiple max={ch.max} choisies={(v ?? []).map(i => i.image)}
            onChange={noms => changer(chemin, noms.map(image => ({ image })))} />
          <Erreur erreurs={erreurs} chemin={cle} /></div>
      )
    default:
      return null
  }
}

export default function EditeurDiapo({ diapo, formes, code, images, erreurs, onChange }) {
  const champs = formes.formes[diapo.type] ?? []
  const [titre, notes] = formes.communs
  return (
    <div className="champs">
      <Champ ch={titre} diapo={diapo} prefixe={[]} onChange={onChange} erreurs={erreurs} code={code} images={images} />
      {champs.map(ch => <Champ key={ch.cle} ch={ch} diapo={diapo} prefixe={[]} onChange={onChange} erreurs={erreurs}
        code={code} images={images} />)}
      <Champ ch={notes} diapo={diapo} prefixe={[]} onChange={onChange} erreurs={erreurs} code={code} images={images} />
    </div>
  )
}
