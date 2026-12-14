"""Rendu de l'aperçu : .pptx -> PDF (LibreOffice) -> JPEG filigranés."""
import os

import pytest
from PIL import Image

from extraction.conversion import _soffice
from generateur import rendu
from generateur.construire import construire
from generateur.rendu import RenduImpossible, filigraner, pptx_en_images

EXEMPLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'exemples', 'soutenance_exemple.json')


def test_filigrane_couvre_toute_l_image():
    f = filigraner(Image.new('RGB', (1280, 720), 'white'))
    assert f.size == (1280, 720)
    for x0, y0 in ((0, 0), (640, 0), (0, 360), (640, 360)):
        quart = f.crop((x0, y0, x0 + 640, y0 + 360)).convert('L')
        assert quart.getextrema()[0] < 250, (x0, y0)


def test_filigrane_laisse_lire():
    f = filigraner(Image.new('RGB', (1280, 720), 'white')).convert('L')
    assert f.getextrema()[0] >= 150  # semi-transparent : jamais un trait sombre sur le contenu


def test_sans_libreoffice(monkeypatch, tmp_path):
    monkeypatch.setattr(rendu, '_soffice', lambda: None)
    (tmp_path / 'x.pptx').write_bytes(b'')
    with pytest.raises(RenduImpossible):
        pptx_en_images(tmp_path / 'x.pptx', tmp_path / 'images')


@pytest.mark.skipif(_soffice() is None, reason='LibreOffice absent')
def test_pptx_en_images(tmp_path):
    pptx = tmp_path / 'exemple.pptx'
    n = construire(EXEMPLE, str(pptx))['n']
    appels = []
    images = pptx_en_images(pptx, tmp_path / 'images', lambda fait, total: appels.append((fait, total)))
    assert [p.name for p in images] == [f'{i}.jpg' for i in range(1, n + 1)]
    with Image.open(images[0]) as im:
        assert im.format == 'JPEG' and im.width == 1280
    assert not list(tmp_path.rglob('*.pdf'))
    assert appels[-1] == (n, n)
