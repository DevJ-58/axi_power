"""Lecture d'un Word : titres, paragraphes, tableaux, images et légendes ; les pages viennent de sa conversion en PDF."""
import io
import re
from pathlib import Path

from extraction.modele import Bloc, DocumentExtrait
from extraction.refus import FichierRefuse
from extraction.texte import RE_LEGENDE, RE_SOMMAIRE, situer
from extraction.verifier import PAGES_MAX

RE_STYLE_TITRE = re.compile(r'^(?:heading|titre)\s*(\d)$', re.IGNORECASE)
RE_STYLE_SOMMAIRE = re.compile(r'^(?:toc|table des mati[eè]res)\s*\d+$', re.IGNORECASE)
RE_NIVEAU_1 = re.compile(r'^(?:[IVXLC]+\s*[.\-–)]|(?:chapitre|partie)\b)', re.IGNORECASE)
RE_NIVEAU_2 = re.compile(r'^\d+\.\d+')
EMU_PAR_CM = 360000
IMAGE_MIN_CM = 2
PAGE_VIDE = 30


def _nom_style(p) -> str:
    try:
        return p.style.name or ''
    except Exception:
        return ''


def _tout_en_gras(p) -> bool:
    runs = [r for r in p.runs if r.text.strip()]
    if not runs:
        return False
    try:
        style_gras = bool(p.style.font.bold)
    except Exception:
        style_gras = False
    return all(r.bold or (r.bold is None and style_gras) for r in runs)


def _niveau_titre(p, texte: str) -> int | None:
    style = _nom_style(p)
    m = RE_STYLE_TITRE.match(style)
    if m:
        return int(m.group(1))
    if style.lower() in ('title', 'titre'):
        return 1
    if _tout_en_gras(p) and len(texte) <= 100 and not texte.endswith('.'):
        if RE_NIVEAU_1.match(texte):
            return 1
        return 2
    return None


def _images(p, doc, dossier_images: Path, compteur: list[int]) -> list[str]:
    """Images d'un paragraphe affichées à au moins 2 x 2 cm, enregistrées en PNG."""
    from docx.oxml.ns import qn
    from PIL import Image

    noms = []
    for dessin in p._p.iter(qn('w:drawing')):
        etendue = dessin.find('.//' + qn('wp:extent'))
        blip = dessin.find('.//' + qn('a:blip'))
        if etendue is None or blip is None:
            continue
        if int(etendue.get('cx', 0)) < IMAGE_MIN_CM * EMU_PAR_CM or int(etendue.get('cy', 0)) < IMAGE_MIN_CM * EMU_PAR_CM:
            continue
        partie = doc.part.related_parts.get(blip.get(qn('r:embed')))
        if partie is None:
            continue
        try:
            image = Image.open(io.BytesIO(partie.blob))
            image.load()
        except Exception:
            continue  # format que Pillow ne lit pas (EMF...) : on ne l'invente pas
        if image.mode not in ('RGB', 'RGBA', 'L', 'LA'):
            image = image.convert('RGBA' if 'A' in image.mode else 'RGB')
        compteur[0] += 1
        nom = f'd{compteur[0]:03d}.png'
        dossier_images.mkdir(parents=True, exist_ok=True)
        image.save(dossier_images / nom, 'PNG')
        noms.append(nom)
    return noms


def _cellules(table) -> list[list[str]]:
    lignes = []
    for rangee in table.rows:
        ligne, vues = [], set()
        for cellule in rangee.cells:
            if id(cellule._tc) in vues:  # cellule fusionnée : python-docx la répète
                continue
            vues.add(id(cellule._tc))
            ligne.append(' '.join(cellule.text.split()))
        lignes.append(ligne)
    return lignes


def _lier_legendes(blocs: list[Bloc]) -> None:
    for i, b in enumerate(blocs):
        if b.type != 'legende':
            continue
        voisins = [blocs[j] for j in (i - 1, i + 1) if 0 <= j < len(blocs) and blocs[j].type in ('tableau', 'image')]
        if not voisins:
            continue
        prefere = 'tableau' if b.texte.lower().startswith('tableau') else 'image'
        b.lie_a = next((v.id for v in voisins if v.type == prefere), voisins[0].id)


def extraire_docx(chemin: Path, dossier_images: Path, pdf: Path) -> DocumentExtrait:
    import pdfplumber
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    with pdfplumber.open(pdf) as lecteur:
        if len(lecteur.pages) > PAGES_MAX:
            raise FichierRefuse('pages', n=len(lecteur.pages))
        textes_pages = [(p.extract_text() or '') for p in lecteur.pages]

    doc = Document(str(chemin))
    dossier_images = Path(dossier_images)
    blocs: list[Bloc] = []
    compteur = [0]
    page = 1

    def ajouter(type_, texte='', **champs):
        nonlocal page
        if texte:
            page = situer(textes_pages, texte, depuis=page) or page
        blocs.append(Bloc(len(blocs) + 1, type_, page, texte, **champs))

    for enfant in doc.element.body.iterchildren():
        balise = enfant.tag.rsplit('}', 1)[-1]
        if balise == 'tbl':
            lignes = _cellules(Table(enfant, doc))
            texte = ' '.join(c for ligne in lignes for c in ligne if c)
            if texte:
                ajouter('tableau', texte, lignes=lignes)
            continue
        if balise != 'p':
            continue
        p = Paragraph(enfant, doc)
        texte = ' '.join(p.text.split())
        style = _nom_style(p)
        if texte and not RE_STYLE_SOMMAIRE.match(style) and not RE_SOMMAIRE.search(p.text):
            if style.lower() in ('caption', 'légende', 'legende') or RE_LEGENDE.match(texte):
                ajouter('legende', texte)
            else:
                niveau = _niveau_titre(p, texte)
                if niveau is not None:
                    ajouter('titre', texte, niveau=niveau, gras=_tout_en_gras(p))
                else:
                    ajouter('paragraphe', texte, gras=_tout_en_gras(p))
        for nom in _images(p, doc, dossier_images, compteur):
            ajouter('image', image=nom)

    _lier_legendes(blocs)
    pages_sans_texte = [i + 1 for i, t in enumerate(textes_pages) if len(t.strip()) < PAGE_VIDE]
    return DocumentExtrait('docx', len(textes_pages), blocs, textes_pages, pages_sans_texte)
