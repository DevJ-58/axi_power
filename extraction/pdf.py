"""Extraction d'un PDF : titres, paragraphes, tableaux, images et légendes, chacun avec sa page."""
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from extraction.modele import Bloc, DocumentExtrait
from extraction.texte import RE_NUMERO, RE_NUMERO_PAGE, RE_SOMMAIRE, normaliser, recoller

MARGE_HAUT_BAS = 0.08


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

    def dedans(m):
        return any(x0 - 1 <= m['x0'] and m['x1'] <= x1 + 1 and t - 1 <= m['top'] and m['bottom'] <= b + 1
                   for x0, t, x1, b in exclure)

    mots = sorted((m for m in mots if not dedans(m)), key=lambda m: (round(m['top']), m['x0']))
    groupes: list[list[dict]] = []
    for m in mots:
        if groupes and abs(groupes[-1][0]['top'] - m['top']) <= 3:
            groupes[-1].append(m)
        else:
            groupes.append([m])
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


def est_titre(l: Ligne, corps: float) -> bool:
    t = l.texte.strip()
    if not t or len(t) > 150 or RE_SOMMAIRE.search(t) or RE_NUMERO_PAGE.match(t):
        return False
    if l.taille >= corps * 1.15:
        return True
    if l.gras and len(t) <= 100 and not t.endswith('.'):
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
        if est_titre(l, corps):
            dernier = elements[-1] if elements else None
            if (dernier and dernier.type == 'titre' and precedente is not None and precedente.page == l.page
                    and dernier.taille == l.taille and l.top - precedente.top < l.taille * 1.8
                    and not RE_NUMERO.match(l.texte)):
                dernier.texte = recoller(dernier.texte, l.texte)  # titre sur deux lignes
            else:
                elements.append(Element(l.page, l.top, 'titre', l.texte, l.taille, niveau(l), l.gras))
        else:
            dernier = elements[-1] if elements else None
            continuer = (dernier is not None and dernier.type == 'paragraphe' and precedente is not None
                         and precedente.page == l.page and not est_titre(precedente, corps)
                         and abs(precedente.taille - l.taille) < .6
                         and l.top - precedente.top <= interligne * 1.3
                         and not (precedente.texte.rstrip().endswith(('.', '!', '?', ':'))
                                  and (precedente.x1 - precedente.x0) < largeur_max[l.page] * 0.85))
            if continuer:
                dernier.texte = recoller(dernier.texte, l.texte)
            else:
                elements.append(Element(l.page, l.top, 'paragraphe', l.texte, l.taille, None, l.gras))
        precedente = l
    return elements


def _appliquer_signets(elements: list[Element], signets: list[tuple[str, int, int]]) -> None:
    for e in elements:
        cle = normaliser(e.texte)
        for titre, niveau, page in signets:
            if page == e.page and titre and (cle == titre or (len(titre) > 8 and cle.startswith(titre))):
                e.type, e.niveau = 'titre', niveau
                break


def en_blocs(elements: list[Element]) -> list[Bloc]:
    blocs = []
    for e in sorted(elements, key=lambda e: (e.page, e.top)):
        b = Bloc(len(blocs) + 1, e.type, e.page, e.texte.strip(), gras=e.gras)
        if e.type == 'titre':
            b.niveau = e.niveau
        if e.type == 'tableau':
            b.lignes = e.lignes
        if e.type == 'image':
            b.image = e.image
        blocs.append(b)
    return blocs


def extraire_pdf(chemin: Path, dossier_images: Path) -> DocumentExtrait:
    import pdfplumber

    chemin = Path(chemin)
    with pdfplumber.open(chemin) as pdf:
        pages = pdf.pages
        textes_pages = [(p.extract_text() or '') for p in pages]
        lignes_par_page = [lignes_de_page(p, i + 1) for i, p in enumerate(pages)]
        hauteurs = [float(p.height) for p in pages]
    lignes_par_page = retirer_entetes(lignes_par_page, hauteurs)
    toutes = [l for lp in lignes_par_page for l in lp]
    corps = taille_du_corps(toutes)
    elements = elements_texte(toutes, corps)
    _appliquer_signets(elements, _signets(chemin))
    return DocumentExtrait('pdf', len(textes_pages), en_blocs(elements), textes_pages, [])
