"""Fabrique de documents de test (aucun document d'étudiant réel dans le dépôt)."""
import io
from pathlib import Path

from PIL import Image, ImageDraw
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfgen import canvas

POLICES = {'titre1': ('Helvetica-Bold', 18), 'titre2': ('Helvetica-Bold', 14), 'gras': ('Helvetica-Bold', 11),
           'para': ('Helvetica', 11), 'legende': ('Helvetica-Oblique', 10), 'lignes': ('Helvetica', 11)}


def image_png(w=600, h=400, couleur=(200, 18, 31)) -> bytes:
    im = Image.new('RGB', (w, h), (240, 240, 240))
    d = ImageDraw.Draw(im)
    d.ellipse((w * .2, h * .2, w * .8, h * .8), fill=couleur)
    tampon = io.BytesIO()
    im.save(tampon, 'PNG')
    return tampon.getvalue()


def faire_pdf(chemin, pages, entete=None, pied_numero=True, signets=None):
    """pages : liste de pages ; chaque page est une liste de (genre, contenu).
    Genres : titre1, titre2, gras, para, lignes (liste de lignes), legende,
    sommaire (liste (titre, page)), tableau (liste de lignes), image ((w_pt, h_pt))."""
    largeur, hauteur = A4
    c = canvas.Canvas(str(chemin), pagesize=A4)
    marge = 70
    for n, elements in enumerate(pages, 1):
        if entete:
            c.setFont('Helvetica', 9)
            c.drawString(marge, hauteur - 40, entete)
        y = hauteur - 90
        for genre, contenu in elements:
            if genre in ('titre1', 'titre2', 'gras', 'para', 'legende'):
                police, taille = POLICES[genre]
                c.setFont(police, taille)
                if genre in ('titre1', 'titre2'):
                    y -= taille * .6
                for ligne in simpleSplit(contenu, police, taille, largeur - 2 * marge):
                    c.drawString(marge, y, ligne)
                    y -= taille * 1.35
                y -= taille * .8
            elif genre == 'lignes':
                c.setFont('Helvetica', 11)
                for ligne in contenu:
                    c.drawString(marge, y, ligne)
                    y -= 11 * 1.35
                y -= 9
            elif genre == 'sommaire':
                c.setFont('Helvetica', 11)
                for titre, page in contenu:
                    c.drawString(marge, y, f'{titre} ' + '.' * 40 + f' {page}')
                    y -= 18
                y -= 10
            elif genre == 'tableau':
                c.setFont('Helvetica', 10)
                n_col = len(contenu[0])
                lc, hl = (largeur - 2 * marge) / n_col, 20
                for i, ligne in enumerate(contenu):
                    for j, cellule in enumerate(ligne):
                        x0, y0 = marge + j * lc, y - (i + 1) * hl
                        c.rect(x0, y0, lc, hl)
                        c.drawString(x0 + 4, y0 + 6, cellule)
                y -= len(contenu) * hl + 16
            elif genre == 'image':
                w, h = contenu
                c.drawImage(ImageReader(io.BytesIO(image_png())), marge, y - h, w, h)
                y -= h + 14
            else:
                raise ValueError(genre)
        if signets:
            for i, (titre, niveau, page) in enumerate(signets):
                if page == n:
                    cle = f's{i}'
                    c.bookmarkPage(cle)
                    c.addOutlineEntry(titre, cle, level=niveau - 1)
        if pied_numero:
            c.setFont('Helvetica', 9)
            c.drawCentredString(largeur / 2, 30, str(n))
        c.showPage()
    c.save()
    return Path(chemin)


def faire_pdf_image(chemin, n_pages, pages_texte=()):
    """Pages entièrement occupées par une image (page scannée simulée) ; pages_texte : numéros de pages en texte."""
    largeur, hauteur = A4
    c = canvas.Canvas(str(chemin), pagesize=A4)
    for n in range(1, n_pages + 1):
        if n in pages_texte:
            c.setFont('Helvetica', 11)
            for i in range(12):
                c.drawString(70, hauteur - 90 - i * 16, f'Ligne de texte numéro {i} de la page {n}, lisible et complète.')
        else:
            c.drawImage(ImageReader(io.BytesIO(image_png(800, 1130, (90, 90, 90)))), 10, 10, largeur - 20, hauteur - 20)
        c.showPage()
    c.save()
    return Path(chemin)


def faire_docx(chemin, elements):
    """Éléments : ('titre', niveau, texte), ('gras', texte), ('para', texte), ('tableau', lignes),
    ('image', (w_cm, h_cm)), ('legende', texte), ('saut',), ('sommaire', [(titre, page)])."""
    from docx import Document
    from docx.shared import Cm

    doc = Document()
    for e in elements:
        genre = e[0]
        if genre == 'titre':
            doc.add_heading(e[2], level=e[1])
        elif genre == 'gras':
            doc.add_paragraph().add_run(e[1]).bold = True
        elif genre == 'para':
            doc.add_paragraph(e[1])
        elif genre == 'tableau':
            t = doc.add_table(rows=len(e[1]), cols=len(e[1][0]))
            for i, ligne in enumerate(e[1]):
                for j, cellule in enumerate(ligne):
                    t.cell(i, j).text = cellule
        elif genre == 'image':
            w, h = e[1]
            doc.add_picture(io.BytesIO(image_png()), width=Cm(w), height=Cm(h))
        elif genre == 'legende':
            doc.add_paragraph(e[1], style='Caption')
        elif genre == 'saut':
            doc.add_page_break()
        elif genre == 'sommaire':
            for titre, page in e[1]:
                doc.add_paragraph(f'{titre}\t' + '.' * 30 + f' {page}')
        else:
            raise ValueError(genre)
    doc.save(str(chemin))
    return Path(chemin)
