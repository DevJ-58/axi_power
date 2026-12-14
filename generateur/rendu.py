"""Aperçu : le .pptx devient des JPEG filigranés (LibreOffice -> PDF -> pypdfium2 -> Pillow).

Le même chemin en local et en ligne. Le PDF intermédiaire est toujours effacé ; seules les images
filigranées sortent d'ici.
"""
import shutil
import tempfile
from collections.abc import Callable
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from extraction.conversion import ConversionImpossible, _soffice, convertir_en_pdf
from generateur.texte import DOSSIERS

LARGEUR = 1280
QUALITE = 70
DELAI_S = 180
FILIGRANE = 'APERÇU · axi_power'
ENCRE = (128, 128, 128, 90)  # gris semi-transparent : se voit sur fond clair comme sur fond sombre


POLICES_FILIGRANE = ('segoeuib.ttf', 'arialbd.ttf', 'DejaVuSans-Bold.ttf', 'dejavu/DejaVuSans-Bold.ttf')


class RenduImpossible(RuntimeError):
    pass


def _police(taille: int):
    """Une police avec les accents (le « Ç » d'APERÇU) ; celle de Pillow en dernier recours."""
    for dossier in DOSSIERS:
        for nom in POLICES_FILIGRANE:
            chemin = Path(dossier) / nom
            if chemin.is_file():
                return ImageFont.truetype(str(chemin), taille)
    return ImageFont.load_default(size=taille)


def filigraner(image: Image.Image) -> Image.Image:
    """Le texte FILIGRANE répété en diagonale sur toute l'image."""
    base = image.convert('RGBA')
    l, h = base.size
    police = _police(max(24, l // 26))
    calque = Image.new('RGBA', (l * 2, h * 2), (0, 0, 0, 0))
    dessin = ImageDraw.Draw(calque)
    gauche, haut, droite, bas = dessin.textbbox((0, 0), FILIGRANE, font=police)
    pas_x, pas_y = (droite - gauche) + l // 10, (bas - haut) * 4
    for rang, y in enumerate(range(0, h * 2, pas_y)):
        for x in range(-(rang % 2) * pas_x // 2, l * 2, pas_x):
            dessin.text((x, y), FILIGRANE, font=police, fill=ENCRE)
    calque = calque.rotate(30, resample=Image.BICUBIC)
    calque = calque.crop((l // 2, h // 2, l // 2 + l, h // 2 + h))
    return Image.alpha_composite(base, calque).convert('RGB')


def pptx_en_images(pptx: Path, dossier: Path,
                   avancer: Callable[[int, int], None] | None = None) -> list[Path]:
    """Écrit 1.jpg … N.jpg dans dossier (1280 px de large) ; avancer(fait, total) après chaque image."""
    if _soffice() is None:
        raise RenduImpossible('LibreOffice absent')
    import pypdfium2 as pdfium

    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    travail = Path(tempfile.mkdtemp(prefix='apercu_', dir=dossier))
    try:
        try:
            pdf = convertir_en_pdf(Path(pptx), travail, delai=DELAI_S)
        except ConversionImpossible as e:
            raise RenduImpossible(str(e)) from None
        document = pdfium.PdfDocument(str(pdf))
        try:
            total, sorties = len(document), []
            for i in range(total):
                page = document[i]
                image = page.render(scale=LARGEUR / page.get_width()).to_pil()
                if image.width != LARGEUR:
                    image = image.resize((LARGEUR, round(image.height * LARGEUR / image.width)))
                chemin = dossier / f'{i + 1}.jpg'
                filigraner(image).save(chemin, 'JPEG', quality=QUALITE)
                sorties.append(chemin)
                if avancer:
                    avancer(i + 1, total)
        finally:
            document.close()
        return sorties
    finally:
        shutil.rmtree(travail, ignore_errors=True)  # le PDF ne sort jamais d'ici
