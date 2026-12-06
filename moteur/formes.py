"""Les formes de diapo qu'une partie permet, leurs limites, et la conversion en diapo du générateur.

Le code décide des formes d'après le contenu réel de la partie : un tableau seulement s'il y en a
un, un graphique seulement à partir d'une colonne de nombres d'un tableau, une image seulement si
la partie en a une. Les cellules, les valeurs du graphique et les légendes sont recopiées du
document par le code : l'IA ne les écrit jamais.
"""
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from extraction.modele import Bloc, DocumentExtrait
from moteur.nombres import controles, nombres

# Caractères au plus, après remise des vrais noms ; mesurés avec le générateur (polices de Sève).
LIMITES = {
    'titre': 70, 'puce_titre': 22, 'puce_texte': 80, 'valeur': 10, 'libelle': 60,
    'etape_titre': 24, 'etape_texte': 80, 'cycle_etape': 36, 'ba_titre': 18, 'ba_point': 60,
    'question': 150, 'sous_texte': 50, 'texte_image': 320, 'serie': 30, 'cellule': 24, 'legende': 72,
}
BORNES = {'points_cles': ('puces', 2, 5), 'chiffres_cles': ('valeurs', 2, 4), 'processus': ('etapes', 3, 5),
          'cycle': ('etapes', 3, 5), 'galerie': ('images', 2, 4)}
FORMES_GRAPHIQUE = ('barres', 'colonnes', 'ligne', 'anneau')
RANGEES_MAX, COLONNES_MAX = 6, 5
INTERDITS = ('[E-MAIL]', '[TÉLÉPHONE]')

_CELLULE_NOMBRE = re.compile(r'^\s*[-−]?\d[\d   .,]*\s*(%|[A-Za-zÀ-ÿ/²³µ]{1,6})?\s*$')
_QUESTION = re.compile(r'[^.!?\n]*\?')
_MILLIERS = re.compile(r'\d[.,]\d{3}(?!\d)')  # « 1.250 » : mille ou 1,25 ? on ne devine pas


@dataclass
class Ressources:
    tableaux: dict[int, Bloc] = field(default_factory=dict)
    images: dict[int, Bloc] = field(default_factory=dict)
    legendes: dict[int, str] = field(default_factory=dict)  # id de l'image ou du tableau → légende
    questions: list[str] = field(default_factory=list)
    nb_nombres: int = 0


def ressources(doc: DocumentExtrait, blocs_ids: set[int]) -> Ressources:
    r, textes = Ressources(), []
    for b in doc.blocs:
        if b.id not in blocs_ids:
            continue
        if b.type == 'tableau' and b.lignes:
            r.tableaux[b.id] = b
            textes += [c or '' for ligne in b.lignes for c in ligne]
        elif b.type == 'image' and b.image:
            r.images[b.id] = b
        elif b.type == 'legende' and b.lie_a is not None:
            r.legendes[b.lie_a] = b.texte
        elif b.type == 'paragraphe':
            r.questions += [q.strip() for q in _QUESTION.findall(b.texte or '') if len(q.strip()) > 3]
            textes.append(b.texte or '')
    r.nb_nombres = len(controles(' '.join(textes)))
    return r


def colonnes_nombres(tableau: Bloc) -> list[int]:
    lignes = tableau.lignes or []
    if len(lignes) < 2:
        return []
    largeur = min(len(ligne) for ligne in lignes)
    return [j for j in range(largeur) if all(_nombre_sur(ligne[j] or '') for ligne in lignes[1:])]


def _nombre_sur(cellule: str) -> bool:
    ambigu = ('.' in cellule and ',' in cellule) or _MILLIERS.search(cellule)
    return bool(_CELLULE_NOMBRE.match(cellule)) and not ambigu


def formes_permises(r: Ressources) -> list[str]:
    formes = ['points_cles']
    if r.nb_nombres >= 2:
        formes.append('chiffres_cles')
    formes += ['processus', 'cycle', 'avant_apres']
    if r.questions:
        formes.append('question')
    if r.tableaux:
        formes.append('tableau')
    if any(colonnes_nombres(t) for t in r.tableaux.values()):
        formes.append('graphique')
    if r.images:
        formes.append('texte_image')
    if len(r.images) >= 2:
        formes.append('galerie')
    return formes


def _valeur(cellule: str) -> float:
    (n,) = nombres(cellule.replace('−', '-'))[:1] or ['nan']
    return -float(n) if cellule.strip().startswith(('-', '−')) else float(n)


def _rangees(contenu: dict) -> list[int]:
    return [i for i in contenu.get('rangees') or [] if i != 0]


def diapo_generateur(rep: dict, r: Ressources, dossier_images: Path) -> dict:
    """Diapo au format du générateur, à partir d'une réponse de l'IA déjà contrôlée."""
    forme, c = rep['forme'], rep.get('contenu') or {}
    d = {'type': forme, 'titre': rep['titre']}
    if forme in ('points_cles',):
        d['puces'] = [{'titre': p['titre'], 'texte': p['texte']} for p in c['puces']]
    elif forme == 'chiffres_cles':
        d['valeurs'] = [{'valeur': v['valeur'], 'libelle': v['libelle']} for v in c['valeurs']]
    elif forme == 'processus':
        d['etapes'] = [{'titre': e['titre'], 'texte': e['texte']} for e in c['etapes']]
    elif forme == 'cycle':
        d['etapes'] = list(c['etapes'])
    elif forme == 'avant_apres':
        d['avant'] = {'titre': c['avant']['titre'], 'points': list(c['avant']['points'])}
        d['apres'] = {'titre': c['apres']['titre'], 'points': list(c['apres']['points'])}
    elif forme == 'question':
        d['texte'], d['sous_texte'] = c['texte'], c.get('sous_texte', '')
    elif forme == 'tableau':
        lignes = r.tableaux[c['tableau']].lignes
        d['lignes'] = [[lignes[i][j] for j in c['colonnes']] for i in [0] + _rangees(c)]
    elif forme == 'graphique':
        lignes = r.tableaux[c['tableau']].lignes
        rangees = _rangees(c)
        d.update(forme=c['forme'], categories=[lignes[i][c['categories']] for i in rangees],
                 valeurs=[_valeur(lignes[i][c['valeurs']]) for i in rangees],
                 serie=c.get('serie') or lignes[0][c['valeurs']])
        if c.get('chiffre'):
            d['chiffre'] = {'valeur': c['chiffre']['valeur'], 'libelle': c['chiffre']['libelle']}
    elif forme == 'texte_image':
        d['texte'] = c['texte']
        d['image'] = str(dossier_images / r.images[c['image']].image)
        if r.legendes.get(c['image']):
            d['legende'] = r.legendes[c['image']]
    elif forme == 'galerie':
        d['images'] = []
        for i in c['images']:
            im = {'image': str(dossier_images / r.images[i].image)}
            if r.legendes.get(i):
                im['legende'] = r.legendes[i]
            d['images'].append(im)
    return d


def _texte(v) -> bool:
    return isinstance(v, str) and bool(v.strip())


def _plie(t: str) -> str:
    return ''.join(t.split()).lower()


def _d(v) -> dict:
    return v if isinstance(v, dict) else {}


def textes_de(rep: dict) -> list[tuple[str, str]]:
    """(champ de LIMITES, texte) pour chaque texte écrit par l'IA dans une diapo."""
    c, forme, sortie = _d(rep.get('contenu')), rep.get('forme'), [('titre', rep.get('titre'))]
    if forme == 'points_cles':
        for p in c.get('puces') or []:
            sortie += [('puce_titre', _d(p).get('titre')), ('puce_texte', _d(p).get('texte'))]
    elif forme == 'chiffres_cles':
        for v in c.get('valeurs') or []:
            sortie += [('valeur', _d(v).get('valeur')), ('libelle', _d(v).get('libelle'))]
    elif forme == 'processus':
        for e in c.get('etapes') or []:
            sortie += [('etape_titre', _d(e).get('titre')), ('etape_texte', _d(e).get('texte'))]
    elif forme == 'cycle':
        sortie += [('cycle_etape', e) for e in c.get('etapes') or []]
    elif forme == 'avant_apres':
        for cote in ('avant', 'apres'):
            bloc = _d(c.get(cote))
            sortie += [('ba_titre', bloc.get('titre'))] + [('ba_point', p) for p in bloc.get('points') or []]
    elif forme == 'question':
        sortie += [('question', c.get('texte')), ('sous_texte', c.get('sous_texte'))]
    elif forme == 'texte_image':
        sortie.append(('texte_image', c.get('texte')))
    elif forme == 'graphique':
        if c.get('serie'):
            sortie.append(('serie', c.get('serie')))
        if c.get('chiffre'):
            sortie += [('valeur', _d(c['chiffre']).get('valeur')), ('libelle', _d(c['chiffre']).get('libelle'))]
    return sortie


def _entier(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def erreurs_forme(rep: dict, r: Ressources, mesure: Callable[[str], int]) -> list[str]:
    """Ce qui ne va pas dans une diapo de l'IA (liste vide : la diapo convient)."""
    if not isinstance(rep, dict):
        return ['Chaque diapo doit être un objet.']
    forme, c = rep.get('forme'), rep.get('contenu')
    if forme not in formes_permises(r):
        return [f"Forme « {forme} » non permise ici : choisis parmi {', '.join(formes_permises(r))}."]
    if not isinstance(c, dict):
        return ['Le contenu de chaque diapo doit être un objet.']
    erreurs = []
    if forme in BORNES:
        cle, lo, hi = BORNES[forme]
        if not isinstance(c.get(cle), list) or not lo <= len(c[cle]) <= hi:
            erreurs.append(f'{forme} : {cle} doit avoir de {lo} à {hi} éléments.')
    if forme == 'avant_apres':
        for cote in ('avant', 'apres'):
            points = (c.get(cote) or {}).get('points') if isinstance(c.get(cote), dict) else None
            if not isinstance(points, list) or not 2 <= len(points) <= 4:
                erreurs.append(f'avant_apres : {cote}.points doit avoir de 2 à 4 éléments.')
    if forme == 'question' and not any(_plie(str(c.get('texte') or '')) == _plie(q) for q in r.questions):
        erreurs.append('question : recopie exactement une question posée dans le document.')
    if forme in ('tableau', 'graphique'):
        t = r.tableaux.get(c.get('tableau')) if _entier(c.get('tableau')) else None
        if t is None:
            erreurs.append(f"{forme} : tableau inconnu ({', '.join(map(str, r.tableaux)) or 'aucun'} possibles).")
        else:
            hauteur, largeur = len(t.lignes), min(len(ligne) for ligne in t.lignes)
            rangees = c.get('rangees')
            if not isinstance(rangees, list) or not rangees or not all(
                    _entier(i) and 0 <= i < hauteur for i in rangees) or len(_rangees(c)) > RANGEES_MAX - 1:
                erreurs.append(f'{forme} : rangées entre 1 et {hauteur - 1}, {RANGEES_MAX - 1} au plus.')
            if forme == 'tableau':
                cols = c.get('colonnes')
                if not isinstance(cols, list) or not cols or len(cols) > COLONNES_MAX or not all(
                        _entier(j) and 0 <= j < largeur for j in cols):
                    erreurs.append(f'tableau : colonnes entre 0 et {largeur - 1}, {COLONNES_MAX} au plus.')
                elif not erreurs:
                    for i in [0] + _rangees(c):
                        if any(mesure(t.lignes[i][j] or '') > LIMITES['cellule'] for j in cols):
                            erreurs.append('tableau : une cellule gardée est trop longue ; choisis d\'autres colonnes.')
                            break
            else:
                numeriques = colonnes_nombres(t)
                if c.get('valeurs') not in numeriques:
                    erreurs.append(f"graphique : la colonne des valeurs doit contenir des nombres ({numeriques}).")
                if not (_entier(c.get('categories')) and 0 <= c['categories'] < largeur):
                    erreurs.append('graphique : colonne des catégories inconnue.')
                if c.get('forme') not in FORMES_GRAPHIQUE:
                    erreurs.append(f"graphique : forme parmi {', '.join(FORMES_GRAPHIQUE)}.")
                if not erreurs and any(mesure(t.lignes[i][c['categories']] or '') > LIMITES['cellule']
                                       for i in _rangees(c)):
                    erreurs.append('graphique : une catégorie est trop longue ; choisis d\'autres rangées.')
                if c.get('forme') == 'anneau' and not erreurs and any(
                        _valeur(t.lignes[i][c['valeurs']]) < 0 for i in _rangees(c)):
                    erreurs.append('graphique : un anneau ne peut pas montrer une valeur négative.')
    if forme in ('texte_image',) and not (_entier(c.get('image')) and c['image'] in r.images):
        erreurs.append(f"texte_image : image inconnue ({', '.join(map(str, r.images))} possibles).")
    if forme == 'galerie' and isinstance(c.get('images'), list) and any(
            not _entier(i) or i not in r.images for i in c['images']):
        erreurs.append(f"galerie : image inconnue ({', '.join(map(str, r.images))} possibles).")
    for champ, texte in textes_de(rep):
        if champ != 'sous_texte' or texte is not None:  # tout champ demandé est obligatoire
            if not _texte(texte):
                erreurs.append(f'{forme} : un texte ({champ}) est vide.')
            elif mesure(texte) > LIMITES[champ]:
                erreurs.append(f'{forme} : « {texte[:30]}… » dépasse {LIMITES[champ]} caractères ({champ}) : '
                               f'{mesure(texte)} avec les vrais noms.')
    tout = ' '.join(t for _, t in textes_de(rep) if isinstance(t, str)) + ' ' + str(rep.get('notes') or '')
    if any(i in tout for i in INTERDITS):
        erreurs.append('Aucun [E-MAIL] ni [TÉLÉPHONE] sur une diapo ou dans les notes.')
    return erreurs
