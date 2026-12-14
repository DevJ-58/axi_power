"""Le plan modifiable de l'écran Plan : l'étudiant change ses diapos, avec les mêmes contrôles que l'IA.

`soutenance.json` reste la proposition d'origine ; `plan.json` porte les changements. Chaque texte
enregistré est mesuré (LIMITES, BORNES) et chaque chiffre doit être écrit dans les pages de la diapo
(et la suivante, comme pour l'IA). Les images sont rangées par nom de fichier, jamais par chemin.
"""
import copy
from pathlib import Path

from extraction.modele import DocumentExtrait
from moteur.formes import BORNES, FORMES_GRAPHIQUE, LIMITES
from moteur.nombres import absents
from moteur.remplir import _pages_source, source
from moteur.soutenance import doublons

LIMITES_PLAN = {'partie_titre': 70, 'accroche': 120, 'phrase': 150, 'point_conclusion': 80, 'notes': 1500}
POINTS_CONCLUSION_MAX = 4
RANGEES_MAX, COLONNES_MAX = 6, 5
SEPARATEUR = chr(10)


def _bornes(forme: str) -> dict:
    _, lo, hi = BORNES[forme]
    return {'min': lo, 'max': hi}


def _cote(cle: str) -> dict:
    return {'cle': cle, 'type': 'bloc', 'champs': [
        {'cle': 'titre', 'type': 'texte', 'limite': LIMITES['ba_titre']},
        {'cle': 'points', 'type': 'textes', 'min': 2, 'max': 4, 'limite': LIMITES['ba_point']}]}


# Les champs de contenu de chaque forme (le titre et les notes sont communs à toutes).
FORMES: dict[str, list[dict]] = {
    'points_cles': [{'cle': 'puces', 'type': 'objets', **_bornes('points_cles'), 'champs': [
        {'cle': 'titre', 'limite': LIMITES['puce_titre']}, {'cle': 'texte', 'limite': LIMITES['puce_texte']}]}],
    'chiffres_cles': [{'cle': 'valeurs', 'type': 'objets', **_bornes('chiffres_cles'), 'champs': [
        {'cle': 'valeur', 'limite': LIMITES['valeur']}, {'cle': 'libelle', 'limite': LIMITES['libelle']}]}],
    'processus': [{'cle': 'etapes', 'type': 'objets', **_bornes('processus'), 'champs': [
        {'cle': 'titre', 'limite': LIMITES['etape_titre']}, {'cle': 'texte', 'limite': LIMITES['etape_texte']}]}],
    'cycle': [{'cle': 'etapes', 'type': 'textes', **_bornes('cycle'), 'limite': LIMITES['cycle_etape']}],
    'avant_apres': [_cote('avant'), _cote('apres')],
    'question': [{'cle': 'texte', 'type': 'texte', 'limite': LIMITES['question'], 'modifiable': False},
                 {'cle': 'sous_texte', 'type': 'texte', 'limite': LIMITES['sous_texte'], 'facultatif': True}],
    'tableau': [{'cle': 'lignes', 'type': 'grille', 'max_rangees': RANGEES_MAX, 'max_colonnes': COLONNES_MAX,
                 'limite': LIMITES['cellule']}],
    'graphique': [{'cle': 'forme', 'type': 'choix', 'options': list(FORMES_GRAPHIQUE)},
                  {'cle': 'serie', 'type': 'texte', 'limite': LIMITES['serie'], 'facultatif': True},
                  {'cle': 'donnees', 'type': 'graphique', 'limite': LIMITES['cellule']},
                  {'cle': 'chiffre', 'type': 'bloc', 'facultatif': True, 'champs': [
                      {'cle': 'valeur', 'type': 'texte', 'limite': LIMITES['valeur']},
                      {'cle': 'libelle', 'type': 'texte', 'limite': LIMITES['libelle']}]}],
    'texte_image': [{'cle': 'texte', 'type': 'texte', 'limite': LIMITES['texte_image']},
                    {'cle': 'image', 'type': 'image'}],
    'galerie': [{'cle': 'images', 'type': 'images', **_bornes('galerie')}],
}
COMMUNS = [{'cle': 'titre', 'type': 'texte', 'limite': LIMITES['titre']},
           {'cle': 'notes', 'type': 'texte', 'limite': LIMITES_PLAN['notes'], 'facultatif': True}]
_GARDEES = ('id', 'type', 'pages', 'notes', 'titre')


def _nom(chemin: str) -> str:
    return Path(str(chemin).replace('\\', '/')).name


def plan_depuis(soutenance: dict, analyse: dict) -> dict:
    """Le plan modifiable, version 1, tiré de la proposition d'origine."""
    plan_analyse = (analyse.get('plan') or {}).get('parties') or []
    n, parties = 0, []
    for k, partie in enumerate(soutenance.get('parties') or []):
        pa = plan_analyse[k] if k < len(plan_analyse) else {}
        voulues = pa.get('diapos') or []
        diapos = []
        for j, d in enumerate(partie.get('diapos') or []):
            n += 1
            d = copy.deepcopy(d)
            d.pop('source', None)
            d['id'] = f'd{n}'
            d['pages'] = list((voulues[j] if j < len(voulues) else {}).get('pages') or [])
            if d.get('type') == 'texte_image' and d.get('image'):
                d['image'] = _nom(d['image'])
            if d.get('type') == 'galerie':
                for im in d.get('images') or []:
                    im['image'] = _nom(im['image'])
            diapos.append(d)
        parties.append({'titre': partie.get('titre', ''), 'accroche': partie.get('accroche', ''),
                        'pages': list(pa.get('pages') or []), 'diapos': diapos})
    return {'version': 1, 'valide': False, 'parties': parties,
            'conclusion': copy.deepcopy(soutenance.get('conclusion') or {}),
            'notes_fixes': copy.deepcopy(soutenance.get('notes_fixes') or {})}


def images_permises(doc: DocumentExtrait, pages: list[int], deja: list[str]) -> list[dict]:
    """Les images du document dans la plage de pages de la partie, plus celles déjà choisies ailleurs."""
    legendes = {b.lie_a: b.texte for b in doc.blocs if b.type == 'legende' and b.lie_a is not None}
    debut, fin = (pages[0], pages[-1]) if pages else (0, -1)
    toutes = [{'nom': _nom(b.image), 'page': b.page, 'legende': legendes.get(b.id, '')}
              for b in doc.blocs if b.type == 'image' and b.image]
    sortie = [i for i in toutes if i['page'] is not None and debut <= i['page'] <= fin]
    noms = {i['nom'] for i in sortie}
    for nom in deja:
        autre = next((i for i in toutes if i['nom'] == nom), None)
        if autre and nom not in noms:
            sortie.append(autre)
            noms.add(nom)
    return sortie


def _texte(v) -> bool:
    return isinstance(v, str) and bool(v.strip())


def _nombre(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _ecrit_nombre(v) -> str:
    return str(int(v)) if float(v).is_integer() else repr(float(v))


class _Controle:
    def __init__(self):
        self.erreurs: dict[str, str] = {}
        self.textes: list[str] = []

    def texte(self, chemin: str, v, limite: int, facultatif: bool = False, chiffres: bool = True) -> None:
        if v is None and facultatif:
            return
        if not isinstance(v, str):
            self.erreurs.setdefault(chemin, 'Ce champ doit être un texte.')
            return
        if not v.strip() and not facultatif:
            self.erreurs.setdefault(chemin, 'Ce champ ne peut pas être vide.')
        elif len(v) > limite:
            self.erreurs.setdefault(chemin, f'Trop long : {len(v)} caractères pour {limite} au plus.')
        if chiffres:
            self.textes.append(v)

    def liste(self, chemin: str, v, lo: int, hi: int) -> bool:
        if not isinstance(v, list):
            self.erreurs.setdefault(chemin, 'Ce champ doit être une liste.')
            return False
        if not lo <= len(v) <= hi:
            self.erreurs.setdefault(chemin, f'Il faut de {lo} à {hi} éléments.')
        return True


def _champs(c: _Controle, chemin: str, valeur: dict, champs: list[dict]) -> None:
    for ch in champs:
        cle = f"{chemin}{ch['cle']}"
        v = valeur.get(ch['cle']) if isinstance(valeur, dict) else None
        t = ch.get('type', 'texte')
        if t == 'texte':
            c.texte(cle, v, ch['limite'], ch.get('facultatif', False))
        elif t == 'textes':
            if c.liste(cle, v, ch['min'], ch['max']):
                for i, x in enumerate(v):
                    c.texte(f'{cle}.{i}', x, ch['limite'])
        elif t == 'objets':
            if c.liste(cle, v, ch['min'], ch['max']):
                for i, x in enumerate(v):
                    if not isinstance(x, dict):
                        c.erreurs.setdefault(f'{cle}.{i}', 'Élément mal formé.')
                        continue
                    for sous in ch['champs']:
                        c.texte(f"{cle}.{i}.{sous['cle']}", x.get(sous['cle']), sous['limite'])
        elif t == 'bloc':
            if v is None and ch.get('facultatif'):
                continue
            if not isinstance(v, dict):
                c.erreurs.setdefault(cle, 'Élément mal formé.')
                continue
            _champs(c, f'{cle}.', v, ch['champs'])


def _tableau(c: _Controle, d: dict, origine: dict) -> None:
    lignes, ref = d.get('lignes'), origine.get('lignes') or []
    largeur_ref = min((len(r) for r in ref), default=0)
    if not isinstance(lignes, list) or not all(isinstance(r, list) for r in lignes) or not lignes:
        c.erreurs['lignes'] = 'Tableau mal formé.'
        return
    largeurs = {len(r) for r in lignes}
    if len(largeurs) != 1:
        c.erreurs['lignes'] = 'Chaque rangée doit avoir le même nombre de colonnes.'
        return
    largeur = largeurs.pop()
    if not min(2, len(ref)) <= len(lignes) <= len(ref):
        c.erreurs['lignes'] = f'Le tableau garde l’en-tête et de 1 à {len(ref) - 1} rangées : on n’en ajoute pas.'
    elif not min(2, largeur_ref) <= largeur <= largeur_ref:
        c.erreurs['lignes'] = f'Le tableau garde de 2 à {largeur_ref} colonnes : on n’en ajoute pas.'
    connues = {x for r in ref for x in r}  # recopiées du document par le code : seules les nouvelles sont contrôlées
    for i, r in enumerate(lignes):
        for j, x in enumerate(r):
            c.texte(f'lignes.{i}.{j}', x, LIMITES['cellule'], facultatif=True, chiffres=x not in connues)


def _graphique(c: _Controle, d: dict, origine: dict) -> None:
    cats, vals = d.get('categories'), d.get('valeurs')
    n_ref = len(origine.get('categories') or [])
    if not isinstance(cats, list) or not isinstance(vals, list) or len(cats) != len(vals):
        c.erreurs['valeurs'] = 'Autant de catégories que de valeurs.'
        return
    if not min(2, n_ref) <= len(cats) <= n_ref:
        c.erreurs['categories'] = f'Le graphique garde de 2 à {n_ref} rangées : on n’en ajoute pas.'
    cats_ref = set(origine.get('categories') or [])
    vals_ref = {float(v) for v in origine.get('valeurs') or [] if _nombre(v)}
    for i, x in enumerate(cats):
        c.texte(f'categories.{i}', x, LIMITES['cellule'], chiffres=x not in cats_ref)
    for i, v in enumerate(vals):
        if not _nombre(v):
            c.erreurs.setdefault('valeurs', 'Chaque valeur doit être un nombre.')
        elif float(v) not in vals_ref:
            c.textes.append(_ecrit_nombre(v))
    if d.get('forme') not in FORMES_GRAPHIQUE:
        c.erreurs['forme'] = f"Forme parmi {', '.join(FORMES_GRAPHIQUE)}."


def _chiffres(c: _Controle, source_texte: str, pages: str) -> None:
    # un retour à la ligne entre deux textes : « 120 » puis « 135 » ne se lisent pas « 120 135 »
    # les crochets ne sont des repères d'anonymisation que dans le texte de l'IA : ici, « [87 %] » est contrôlé
    ecrit = SEPARATEUR.join(c.textes).replace('[', ' ').replace(']', ' ')
    manquants = list(dict.fromkeys(absents(ecrit, source_texte)))
    if manquants:
        ou = f'tes pages {pages}' if pages else 'ton document'
        c.erreurs['chiffres'] = f"Vérifie ce chiffre : {', '.join(manquants)}. Il n'est pas écrit dans {ou}."


def erreurs_diapo(diapo: dict, origine: dict, doc: DocumentExtrait, permises: list[dict]) -> dict[str, str]:
    """{} si la diapo convient ; sinon {chemin du champ: message}."""
    c = _Controle()
    if not isinstance(diapo, dict) or diapo.get('type') != origine.get('type') or diapo.get('id') != origine.get('id'):
        return {'type': 'On ne change pas la forme d’une diapo.'}
    forme = origine['type']
    c.texte('titre', diapo.get('titre'), LIMITES['titre'], facultatif=forme == 'question')
    c.texte('notes', diapo.get('notes') or '', LIMITES_PLAN['notes'], facultatif=True)
    noms = {i['nom'] for i in permises}
    champs = [ch for ch in FORMES.get(forme, []) if ch['type'] not in ('grille', 'graphique', 'image', 'images', 'choix')]
    _champs(c, '', diapo, champs)
    if forme == 'question' and diapo.get('texte') != origine.get('texte'):
        c.erreurs['texte'] = 'La question vient de ton document : elle ne se change pas.'
    elif forme == 'tableau':
        _tableau(c, diapo, origine)
    elif forme == 'graphique':
        _graphique(c, diapo, origine)
    elif forme == 'texte_image' and diapo.get('image') not in noms:
        c.erreurs['image'] = 'Choisis une image de cette partie de ton document.'
    elif forme == 'galerie':
        images = diapo.get('images')
        if c.liste('images', images, *BORNES['galerie'][1:]):
            if not all(isinstance(i, dict) and i.get('image') in noms for i in images):
                c.erreurs['images'] = 'Choisis des images de cette partie de ton document.'
    pages = origine.get('pages') or []
    _chiffres(c, _pages_source(doc, pages), source(pages))
    return c.erreurs


def preparer_diapo(diapo: dict, origine: dict, permises: list[dict]) -> dict:
    """La diapo telle qu'on l'enregistre : champs connus seulement, pages d'origine, légendes du document."""
    forme = origine['type']
    propre = {k: copy.deepcopy(diapo.get(k)) for k in ('titre', 'notes')}
    propre.update(id=origine['id'], type=forme, pages=list(origine.get('pages') or []))
    for ch in FORMES.get(forme, []):
        cles = ('categories', 'valeurs') if ch['cle'] == 'donnees' else (ch['cle'],)
        for cle in cles:
            if diapo.get(cle) is not None:
                propre[cle] = copy.deepcopy(diapo[cle])
    legendes = {i['nom']: i['legende'] for i in permises if len(i['legende'] or '') <= LIMITES['legende']}
    if forme == 'texte_image':
        if legendes.get(propre.get('image')):
            propre['legende'] = legendes[propre['image']]
    if forme == 'galerie':
        propre['images'] = [{'image': i['image'], **({'legende': legendes[i['image']]} if legendes.get(i['image']) else {})}
                            for i in propre.get('images') or []]
    return propre


def erreurs_partie(partie: dict, doc: DocumentExtrait) -> dict[str, str]:
    c = _Controle()
    c.texte('titre', (partie or {}).get('titre'), LIMITES_PLAN['partie_titre'])
    c.texte('accroche', (partie or {}).get('accroche') or '', LIMITES_PLAN['accroche'], facultatif=True)
    _chiffres(c, ' '.join(doc.textes_pages), '')
    return c.erreurs


def _tout(doc: DocumentExtrait) -> str:
    return ' '.join(doc.textes_pages)


def erreurs_conclusion(conclusion: dict, doc: DocumentExtrait) -> dict[str, str]:
    c, conclusion = _Controle(), conclusion if isinstance(conclusion, dict) else {}
    c.texte('phrase', conclusion.get('phrase') or '', LIMITES_PLAN['phrase'], facultatif=True)
    for cle in ('bilan', 'perspectives'):
        v = conclusion.get(cle) or []
        if c.liste(cle, v, 0, POINTS_CONCLUSION_MAX):
            for i, x in enumerate(v):
                c.texte(f'{cle}.{i}', x, LIMITES_PLAN['point_conclusion'])
    c.texte('notes', conclusion.get('notes') or '', LIMITES_PLAN['notes'], facultatif=True)
    _chiffres(c, _tout(doc), '')
    return c.erreurs


def erreurs_notes_fixes(notes: dict, doc: DocumentExtrait, nb_parties: int) -> dict[str, str]:
    c, notes = _Controle(), notes if isinstance(notes, dict) else {}
    for cle in ('couverture', 'sommaire'):
        c.texte(cle, notes.get(cle) or '', LIMITES_PLAN['notes'], facultatif=True)
    inter = notes.get('intercalaires') or []
    if not isinstance(inter, list) or len(inter) not in (0, nb_parties):
        c.erreurs['intercalaires'] = f'Une note par partie ({nb_parties}).'
    else:
        for i, x in enumerate(inter):
            c.texte(f'intercalaires.{i}', x or '', LIMITES_PLAN['notes'], facultatif=True)
    _chiffres(c, _tout(doc), '')
    return c.erreurs


def alertes_plan(plan: dict, analyse: dict) -> list[dict]:
    sortie, ids = [], [[d['id'] for d in p['diapos']] for p in plan['parties']]
    for p in plan['parties']:
        for d in p['diapos']:
            if (d.get('bloquee') or {}).get('raison') == 'chiffre_inconnu':
                sortie.append({'type': 'chiffre_inconnu', 'diapo': d['id'],
                               'message': f"Vérifie ce chiffre : {', '.join(d['bloquee']['nombres'])}. "
                                          "Il n’est pas écrit dans tes pages."})
            elif (d.get('bloquee') or {}).get('raison') == 'trop_long':
                sortie.append({'type': 'trop_long', 'diapo': d['id'], 'message': d['bloquee']['message']})
    for k, p in enumerate(plan['parties'], 1):  # trop long à la fabrication de l'aperçu
        if (p.get('bloquee') or {}).get('raison') == 'trop_long':
            sortie.append({'type': 'trop_long', 'diapo': f'partie:{k}', 'message': p['bloquee']['message']})
    if ((plan.get('conclusion') or {}).get('bloquee') or {}).get('raison') == 'trop_long':
        sortie.append({'type': 'trop_long', 'diapo': 'conclusion', 'message': plan['conclusion']['bloquee']['message']})
    sans_id = [[{k: v for k, v in d.items() if k not in ('id', 'pages')} for d in p['diapos']] for p in plan['parties']]
    for a in doublons(sans_id):
        sortie.append({**a, 'diapo': ids[a['diapo']['partie'] - 1][a['diapo']['rang'] - 1]})
    for titre in analyse.get('manquantes') or []:
        sortie.append({'type': 'manquante', 'diapo': None, 'message': f'Ton document n’a pas de partie « {titre} ».'})
    ecart = analyse.get('ecart')
    if ecart:
        sortie.append({'type': 'ecart', 'diapo': None,
                       'message': f"Tu as demandé {ecart['demande']} diapos ; ton document en permet "
                                  f"{ecart['possible']} sans rien inventer."})
    return sortie


def soutenance_finale(soutenance: dict, plan: dict, dossier_images: Path) -> dict:
    """Le fichier du générateur : la proposition d'origine, avec les parties, la conclusion et les notes du plan."""
    finale = copy.deepcopy(soutenance)
    parties = []
    for p in plan['parties']:
        diapos = []
        for d in p['diapos']:
            sortie = {k: copy.deepcopy(v) for k, v in d.items() if k not in ('pages', 'bloquee')}  # id gardé : erreurs rattachées au plan
            sortie['source'] = source(d.get('pages') or [])
            if sortie.get('type') == 'texte_image' and sortie.get('image'):
                sortie['image'] = str(Path(dossier_images) / sortie['image'])
            if sortie.get('type') == 'galerie':
                for im in sortie.get('images') or []:
                    im['image'] = str(Path(dossier_images) / im['image'])
            diapos.append(sortie)
        parties.append({'titre': p['titre'], 'accroche': p.get('accroche', ''), 'diapos': diapos})
    finale['parties'] = parties
    finale['conclusion'] = {k: copy.deepcopy(v) for k, v in (plan.get('conclusion') or {}).items() if k != 'bloquee'}
    finale['notes_fixes'] = copy.deepcopy(plan.get('notes_fixes') or {})
    return finale
