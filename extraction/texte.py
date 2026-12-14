"""Outils de texte : normalisation, motifs, page d'un extrait."""
import re
import unicodedata
from functools import lru_cache

RE_NUMERO = re.compile(
    r'^\s*(?:\d+(?:\.\d+)*\.?|[IVXLC]+\s*[.\-–)]|[A-H][.)]|(?i:chapitre|partie|section)\s+[\wIVX]+)\s',
)
RE_LEGENDE = re.compile(r'^(?:figure|fig\.|tableau|photo|image|graphique|carte|source)\s*n?°?\s*\d*\s*[:.\-–—]',
                        re.IGNORECASE)
RE_SOMMAIRE = re.compile(r'(?:\.{4,}|…{2,}|(?:\.\s){4,}|\t)\s*\d{1,3}\s*$')
RE_NUMERO_PAGE = re.compile(r'^\s*(?:[-–]\s*)?(?:page\s+)?\d{1,3}(?:\s*(?:/|sur)\s*\d{1,3})?(?:\s*[-–])?\s*$',
                            re.IGNORECASE)


def sans_accents(t: str) -> str:
    return ''.join(c for c in unicodedata.normalize('NFKD', t) if not unicodedata.combining(c))


CONTROLE = re.compile('[\x00-\x08\x0b-\x1f\x7f]')  # tout sauf tabulation et retour à la ligne


CID = re.compile(r'\(cid:\d+\)')  # le même glyphe illisible, tel que pdfplumber l'écrit


def nettoyer_page(t: str) -> str:
    """Texte d'une page de PDF sans caractères de contrôle. Les PDF de LibreOffice écrivent parfois « é » en
    « e » + un caractère de contrôle : on garde la lettre seule (les comparaisons ignorent déjà les accents)."""
    return CID.sub('', CONTROLE.sub('', t))


def normaliser(t: str) -> str:
    """Pour comparer des textes : minuscules, sans accents, coupures recollées, espaces réduits."""
    t = re.sub(r'(\w)-\s*\n\s*(\w)', r'\1\2', t)
    t = sans_accents(t).lower().replace('’', "'")
    return re.sub(r'\s+', ' ', t).strip()


def recoller(texte: str, ligne: str) -> str:
    """Ajoute une ligne à un paragraphe ; un mot coupé en fin de ligne (irri- / gation) est recollé."""
    if not texte:
        return ligne
    if texte.endswith('-') and ligne[:1].islower() and len(texte) > 1 and texte[-2].isalpha():
        return texte[:-1] + ligne
    return texte + ' ' + ligne


def choisir_cible(legende: str, avant, apres):
    """Objet (tableau ou image) d'une légende parmi ses deux voisins (type, id) ou None.
    Convention française : la légende d'un tableau est au-dessus, celle d'une figure en dessous."""
    if legende.lower().startswith('tableau'):
        ordre = [(apres, 'tableau'), (avant, 'tableau'), (avant, None), (apres, None)]
    else:
        ordre = [(avant, 'image'), (apres, 'image'), (avant, None), (apres, None)]
    for voisin, attendu in ordre:
        if voisin is not None and (attendu is None or voisin[0] == attendu):
            return voisin[1]
    return None


@lru_cache(maxsize=8)
def _pages_normalisees(textes_pages: tuple[str, ...]) -> tuple[str, ...]:
    """Pages normalisées une fois pour toutes, sans les lignes du sommaire (« Introduction ..... 3 »)."""
    return tuple(normaliser(chr(10).join(l for l in t.splitlines() if not RE_SOMMAIRE.search(l))) for t in textes_pages)


def situer(textes_pages: list[str], extrait: str, depuis: int = 1) -> int | None:
    """Numéro de page (à partir de 1) où apparaît le début de l'extrait, en cherchant à partir de `depuis`."""
    cle = normaliser(extrait)[:50]
    if len(cle) < 6:
        return None
    normes = _pages_normalisees(tuple(textes_pages))
    for n in range(max(depuis, 1), len(normes) + 1):
        if cle in normes[n - 1]:
            return n
    # un extrait coupé par un saut de page : on essaie un début plus court
    court = cle[:25]
    for n in range(max(depuis, 1), len(normes) + 1):
        if court in normes[n - 1]:
            return n
    return None
