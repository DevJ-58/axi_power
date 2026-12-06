// La fiche « Ta commande » (à droite sur ordinateur) et sa barre en bas sur téléphone, comme dans la maquette.

import { fcfa } from './format.js'

export function Fiche({ nom, pages, prix, code, type = null, template = null, diapos = null }) {
  const valeur = v => <dd className={v == null ? 'vide' : undefined}>{v ?? '—'}</dd>
  return (
    <aside className="fiche" aria-label="Ta commande">
      <h3><span>Ta commande</span><span>{code ? 'en cours' : 'brouillon'}</span></h3>
      <dl>
        <dt>Document</dt>{valeur(nom)}
        <dt>Pages</dt>{valeur(pages)}
        <dt>Type</dt>{valeur(type)}
        <dt>Template</dt>{valeur(template)}
        <dt>Diapos</dt>{valeur(diapos)}
      </dl>
      <div className="total"><span>Prix</span><b>{prix != null ? `${fcfa(prix)} F` : '—'}</b></div>
      {code && <div className="code">Code de suivi<b>{code}</b></div>}
      <p className="prive">Ton fichier reste privé et il est supprimé au bout de 7 jours.</p>
    </aside>
  )
}

export function BarreFiche({ nom, pages, prix, code }) {
  return (
    <div className="barre-fiche" aria-hidden="true">
      <div className="info">{code ? `Code ${code}` : 'Ta commande'}<b>{nom && pages != null ? `${nom}, ${pages} pages` : nom ?? 'Aucun document'}</b></div>
      <div className="prix">{prix != null ? `${fcfa(prix)} F` : '—'}</div>
    </div>
  )
}
