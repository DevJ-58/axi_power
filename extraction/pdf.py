"""Extraction d'un PDF : titres, paragraphes, tableaux, images et légendes, chacun avec sa page."""
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from extraction.modele import Bloc, DocumentExtrait
from extraction.refus import FichierRefuse
from extraction.texte import (RE_LEGENDE, RE_NUMERO, RE_NUMERO_PAGE, RE_SOMMAIRE, choisir_cible, nettoyer_page, normaliser,
                              recoller)
from extraction.verifier import PAGES_MAX

MARGE_HAUT_BAS = 0.08
IMAGE_MIN = 60          # pt : en dessous, c'est une icône
IMAGE_PAGE_MAX = 0.90   # au-delà, l'image couvre la page (page scannée)
PAGE_VIDE = 30          # caractères : en dessous, la page est « sans texte »
PART_SCANNEE = 0.60
TEXTE_MIN = 200
PIXELS_MAX = 4_000_000  # une image rendue ne dépasse jamais 4 Mpx (mémoire du travailleur)
TITRE_MAX = 150        # caractères : au-delà, c'est une phrase, pas un titre


@dataclass
class Ligne:
    page: int
    texte: str
    taille: float
    gras: bool
    top: float
    bottom: float
    x0: float
    x1: float


@dataclass
class Element:
    """Un élément posé sur la page, avant de devenir un bloc (tri vertical)."""
    page: int
    top: float
    type: str
    bottom: float = 0
    texte: str = ''
    taille: float = 0
    niveau: int | None = None
    gras: bool = False
    lignes: list = field(default_factory=list)
    image: str | None = None


def _est_gras(nom_police: str) -> bool:
    return bool(re.search(r'bold|black|heavy|semibold|demi', nom_police or '', re.IGNORECASE))


def lignes_de_page(page, numero: int, exclure=()) -> list[Ligne]:
    """Regroupe les mots en lignes (à 3 pt près), sans les mots situés dans les cadres `exclure`."""
    mots = page.extract_words(extra_attrs=['size', 'fontname'], keep_blank_chars=False)
    mots = [{**m, 'text': nettoyer_page(m['text'])} for m in mots]  # « e » + contrôle (PDF de LibreOffice)
    mots = [m for m in mots if m['text'].strip()]

    def dedans(m):
        return any(x0 - 1 <= m['x0'] and m['x1'] <= x1 + 1 and t - 1 <= m['top'] and m['bottom'] <= b + 1
                   for x0, t, x1, b in exclure)

    mots = [m for m in mots if not dedans(m)]
    milieu = float(page.width) / 2
    if _deux_colonnes(mots, milieu):  # colonne de gauche entière, puis colonne de droite
        groupes = (_grouper([m for m in mots if m['x0'] < milieu])
                   + _grouper([m for m in mots if m['x0'] >= milieu]))
    else:
        groupes = _grouper(mots)
    lignes = []
    for g in groupes:
        g.sort(key=lambda m: m['x0'])
        texte = ' '.join(m['text'] for m in g)
        poids = Counter()
        for m in g:
            poids[round(m['size'] * 2) / 2] += len(m['text'])
        lignes.append(Ligne(numero, texte, poids.most_common(1)[0][0], all(_est_gras(m['fontname']) for m in g),
                            min(m['top'] for m in g), max(m['bottom'] for m in g),
                            min(m['x0'] for m in g), max(m['x1'] for m in g)))
    return lignes


def _grouper(mots: list[dict]) -> list[list[dict]]:
    """Mots regroupés en lignes, à 3 pt près, de haut en bas."""
    groupes: list[list[dict]] = []
    for m in sorted(mots, key=lambda m: (round(m['top']), m['x0'])):
        if groupes and abs(groupes[-1][0]['top'] - m['top']) <= 3:
            groupes[-1].append(m)
        else:
            groupes.append([m])
    return groupes


def _deux_colonnes(mots: list[dict], milieu: float) -> bool:
    """Vrai si presque aucune ligne ne touche une bande vide au milieu de la page et qu'au moins 5 lignes ont du texte des deux côtés."""
    lignes = _grouper(mots)
    if not lignes:
        return False
    def dans_la_gouttiere(m):  # une vraie gouttière fait au moins 24 pt ; une espace entre deux mots, 3 pt
        return m['x0'] < milieu + 12 and m['x1'] > milieu - 12
    traversent = sum(1 for g in lignes if any(dans_la_gouttiere(m) for m in g))
    deux_cotes = sum(1 for g in lignes if not any(dans_la_gouttiere(m) for m in g)
                     and any(m['x1'] <= milieu for m in g) and any(m['x0'] >= milieu for m in g))
    return deux_cotes >= 5 and traversent <= len(lignes) * 0.1


def _cle_repetition(texte: str) -> str:
    return re.sub(r'\d+', '', normaliser(texte)).strip()


def retirer_entetes(lignes_par_page: list[list[Ligne]], hauteurs: list[float]) -> list[list[Ligne]]:
    """Retire les en-têtes et pieds de page répétés, et les numéros de page."""
    n = len(lignes_par_page)
    seuil = max(3, n / 2)
    compte = Counter()
    for lignes, h in zip(lignes_par_page, hauteurs):
        cles = {_cle_repetition(l.texte) for l in lignes
                if l.top < h * MARGE_HAUT_BAS or l.bottom > h * (1 - MARGE_HAUT_BAS)}
        compte.update(c for c in cles if c)
    repetees = {c for c, k in compte.items() if k >= seuil}
    resultat = []
    for lignes, h in zip(lignes_par_page, hauteurs):
        garde = []
        for l in lignes:
            en_marge = l.top < h * 0.12 or l.bottom > h * 0.88
            if en_marge and RE_NUMERO_PAGE.match(l.texte):
                continue
            if (l.top < h * MARGE_HAUT_BAS or l.bottom > h * (1 - MARGE_HAUT_BAS)) and _cle_repetition(l.texte) in repetees:
                continue
            garde.append(l)
        resultat.append(garde)
    return resultat


def taille_du_corps(lignes: list[Ligne]) -> float:
    poids = Counter()
    for l in lignes:
        poids[l.taille] += len(l.texte)
    return poids.most_common(1)[0][0] if poids else 11.0


def est_titre(l: Ligne, corps: float, largeur_page: float | None = None) -> bool:
    t = l.texte.strip()
    if not t or len(t) > TITRE_MAX or RE_SOMMAIRE.search(t) or RE_NUMERO_PAGE.match(t) or RE_LEGENDE.match(t):
        return False
    if l.taille >= corps * 1.15:
        return True
    pleine_ligne = largeur_page is not None and (l.x1 - l.x0) >= largeur_page * 0.85
    if l.gras and len(t) <= 100 and not t.endswith(('.', ':', '?', ';', ',')) and not pleine_ligne:
        return True
    return bool(RE_NUMERO.match(t) and (l.gras or l.taille > corps) and len(t) <= 120)


def _interligne(lignes: list[Ligne]) -> float:
    ecarts = Counter()
    for a, b in zip(lignes, lignes[1:]):
        if a.page == b.page and abs(a.taille - b.taille) < .6:
            d = round(b.top - a.top, 0)
            if 0 < d < a.taille * 3:
                ecarts[d] += 1
    return ecarts.most_common(1)[0][0] if ecarts else 14.0


def _signets(chemin: Path) -> list[tuple[str, int, int]]:
    """(titre normalisé, niveau, page) pour chaque signet du PDF."""
    from pypdf import PdfReader
    try:
        lecteur = PdfReader(chemin)
        resultat = []

        def parcourir(elements, niveau):
            for e in elements:
                if isinstance(e, list):
                    parcourir(e, niveau + 1)
                else:
                    try:
                        page = lecteur.get_destination_page_number(e) + 1
                    except Exception:
                        continue
                    resultat.append((normaliser(e.title), niveau, page))
        parcourir(lecteur.outline, 1)
        return resultat
    except Exception:
        return []


def elements_texte(lignes: list[Ligne], corps: float) -> list[Element]:
    """Titres et paragraphes d'une suite de lignes (toutes pages), dans l'ordre."""
    interligne = _interligne([l for l in lignes if not est_titre(l, corps)])
    largeur_max = Counter()
    for l in lignes:
        largeur_max[l.page] = max(largeur_max[l.page], l.x1 - l.x0)
    tailles_titres = sorted({l.taille for l in lignes if est_titre(l, corps) and l.taille > corps * 1.05}, reverse=True)

    def niveau(l):
        if l.taille in tailles_titres:
            return min(tailles_titres.index(l.taille) + 1, 3)
        return min(len(tailles_titres) + 1, 3)

    elements: list[Element] = []
    precedente = None
    for l in lignes:
        if RE_SOMMAIRE.search(l.texte):
            precedente = None
            continue
        if est_titre(l, corps, largeur_max[l.page]):
            dernier = elements[-1] if elements else None
            if (dernier and dernier.type == 'titre' and precedente is not None and precedente.page == l.page
                    and dernier.taille == l.taille and l.top - precedente.top < l.taille * 1.8
                    and not RE_NUMERO.match(l.texte)):
                dernier.texte = recoller(dernier.texte, l.texte)  # titre sur deux lignes
                dernier.bottom = l.bottom
            else:
                elements.append(Element(l.page, l.top, 'titre', l.bottom, l.texte, l.taille, niveau(l), l.gras))
        else:
            dernier = elements[-1] if elements else None
            continuer = (dernier is not None and dernier.type == 'paragraphe' and precedente is not None
                         and precedente.page == l.page and not est_titre(precedente, corps, largeur_max[l.page])
                         and abs(precedente.taille - l.taille) < .6
                         and not RE_LEGENDE.match(l.texte) and not RE_LEGENDE.match(dernier.texte)
                         and l.top - precedente.top <= interligne * 1.3
                         and not (precedente.texte.rstrip().endswith(('.', '!', '?', ':'))
                                  and (precedente.x1 - precedente.x0) < largeur_max[l.page] * 0.85))
            if continuer:
                dernier.texte = recoller(dernier.texte, l.texte)
                dernier.bottom = l.bottom
            else:
                elements.append(Element(l.page, l.top, 'paragraphe', l.bottom, l.texte, l.taille, None, l.gras))
        precedente = l
    for e in elements:  # titre recollé devenu trop long, ou question : c'est une phrase
        if e.type == 'titre' and (len(e.texte) > TITRE_MAX or e.texte.rstrip().endswith('?')):
            e.type, e.niveau = 'paragraphe', None
    return elements


def _appliquer_signets(elements: list[Element], signets: list[tuple[str, int, int]]) -> None:
    for e in elements:
        cle = normaliser(e.texte)
        for titre, niveau, page in signets:
            if page == e.page and titre and (cle == titre or (len(titre) > 8 and cle.startswith(titre))):
                e.type, e.niveau = 'titre', niveau
                break


def en_blocs(elements: list[Element]) -> list[Bloc]:
    ordre = sorted(elements, key=lambda e: (e.page, e.top))
    blocs = []
    for e in ordre:
        b = Bloc(len(blocs) + 1, e.type, e.page, e.texte.strip(), gras=e.gras)
        if e.type == 'titre':
            b.niveau = e.niveau
        if e.type == 'tableau':
            b.lignes = e.lignes
        if e.type == 'image':
            b.image = e.image
        blocs.append(b)
    _lier_legendes(ordre, blocs)
    return blocs


def _lier_legendes(ordre: list[Element], blocs: list[Bloc]) -> None:
    """Un paragraphe « Figure 1 : ... » juste avant ou après un tableau ou une image de la même page devient sa légende."""
    for i, (e, b) in enumerate(zip(ordre, blocs)):
        if b.type != 'paragraphe' or not RE_LEGENDE.match(b.texte):
            continue
        def voisin(j):
            if 0 <= j < len(blocs) and blocs[j].type in ('tableau', 'image') and blocs[j].page == b.page:
                return blocs[j].type, blocs[j].id
            return None
        cible = choisir_cible(b.texte, voisin(i - 1), voisin(i + 1))
        if cible is not None:
            b.type, b.lie_a = 'legende', cible


def _cellules(tableau) -> list[list[str]]:
    return [[' '.join((c or '').split()) for c in ligne] for ligne in tableau.extract()]


def _images(page, numero: int, dossier_images: Path) -> list[Element]:
    """Images d'au moins 60 x 60 pt, rendues en PNG à 150 dpi ; une image qui couvre la page est ignorée."""
    surface_page = float(page.width) * float(page.height)
    elements, n = [], 0
    for im in sorted(page.images, key=lambda im: (im['top'], im['x0'])):
        x0, top = max(float(im['x0']), 0), max(float(im['top']), 0)
        x1, bottom = min(float(im['x1']), float(page.width)), min(float(im['bottom']), float(page.height))
        w, h = x1 - x0, bottom - top
        if w < IMAGE_MIN or h < IMAGE_MIN or w * h > surface_page * IMAGE_PAGE_MAX:
            continue
        n += 1
        nom = f'p{numero:03d}_{n}.png'
        dossier_images.mkdir(parents=True, exist_ok=True)
        resolution = min(150, 72 * (PIXELS_MAX / (w * h)) ** 0.5)
        try:
            page.crop((x0, top, x1, bottom)).to_image(resolution=resolution).save(dossier_images / nom)
        except Exception:
            n -= 1
            continue  # image impossible à rendre : on la laisse de côté plutôt que d'en inventer une
        elements.append(Element(numero, top, 'image', bottom, image=nom))
    return elements


def extraire_pdf(chemin: Path, dossier_images: Path) -> DocumentExtrait:
    import pdfplumber

    chemin, dossier_images = Path(chemin), Path(dossier_images)
    with pdfplumber.open(chemin) as pdf:
        pages = pdf.pages
        if len(pages) > PAGES_MAX:
            raise FichierRefuse('pages', n=len(pages))
        textes_pages = [nettoyer_page(p.extract_text() or '') for p in pages]
        lignes_par_page, objets, hauteurs = [], [], []
        for i, p in enumerate(pages, 1):
            tableaux = p.find_tables()
            lignes_par_page.append(lignes_de_page(p, i, exclure=[t.bbox for t in tableaux]))
            for t in tableaux:
                cellules = _cellules(t)
                texte = ' '.join(c for ligne in cellules for c in ligne if c)
                objets.append(Element(i, float(t.bbox[1]), 'tableau', float(t.bbox[3]), texte, lignes=cellules))
            objets.extend(_images(p, i, dossier_images))
            hauteurs.append(float(p.height))
    lignes_par_page = retirer_entetes(lignes_par_page, hauteurs)

    caracteres = [sum(len(l.texte) for l in lp) for lp in lignes_par_page]
    for o in objets:
        if o.type == 'tableau':
            caracteres[o.page - 1] += len(o.texte)
    pages_sans_texte = [i + 1 for i, c in enumerate(caracteres) if c < PAGE_VIDE]
    if pages and (len(pages_sans_texte) > PART_SCANNEE * len(pages)
                  or (sum(caracteres) < TEXTE_MIN and pages_sans_texte)):
        raise FichierRefuse('scanne')

    toutes = [l for lp in lignes_par_page for l in lp]
    corps = taille_du_corps(toutes)
    elements = elements_texte(toutes, corps)
    _appliquer_signets(elements, _signets(chemin))
    return DocumentExtrait('pdf', len(textes_pages), en_blocs(elements + objets), textes_pages, pages_sans_texte)
