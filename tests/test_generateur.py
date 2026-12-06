"""Tests du générateur : python -m pytest -q"""
import json
import os
import zipfile

import pytest
from pptx import Presentation

from generateur.construire import ErreurSoutenance, charger, construire
from generateur.palette import Palette
from generateur.texte import TexteTropLong, ajuster
from generateur.transitions import planifier

ICI = os.path.dirname(os.path.abspath(__file__))
EXEMPLE = os.path.join(ICI, '..', 'exemples', 'soutenance_exemple.json')


def test_palette_refuse_une_quatrieme_couleur():
    with pytest.raises(ValueError):
        Palette.depuis({'fond': '#FFFFFF', 'principal': '#0A9D52', 'fonce': '#06331D', 'accent': '#B8F23C'})


def test_un_mot_trop_long_n_est_jamais_coupe():
    with pytest.raises(TexteTropLong):
        ajuster('Anticonstitutionnellement', 120, 200, 28, 20, 'Syne', True, 1.2)


def test_json_invalide_explique_le_probleme(tmp_path):
    f = tmp_path / 'mauvais.json'
    f.write_text(json.dumps({'meta': {}, 'parties': []}), encoding='utf-8')
    with pytest.raises(ErreurSoutenance) as e:
        charger(str(f))
    assert 'meta.titre' in str(e.value)


def test_transitions_jamais_deux_fois_la_meme_hors_morph():
    roles = [('ouverture', 'graine')] + [('contenu', 'chiffres_cles')] * 4 + [('intercalaire', 'intercalaire')] * 3
    t = [f for f, _ in planifier(roles)]
    assert all(not (a == b and a != 'morph') for a, b in zip(t[1:], t[2:]))


@pytest.fixture(scope='module')
def exemple(tmp_path_factory):
    sortie = str(tmp_path_factory.mktemp('sortie') / 'exemple.pptx')
    return construire(EXEMPLE, sortie), sortie


def test_exemple_complet_sans_erreur(exemple):
    rapport, sortie = exemple
    assert rapport['ok'], rapport['texte']
    assert rapport['n'] >= 25
    prs = Presentation(sortie)
    assert len(prs.slides) == rapport['n']


def test_chaque_transition_a_un_repli(exemple):
    _, sortie = exemple
    with zipfile.ZipFile(sortie) as z:
        diapos = [n for n in z.namelist() if n.startswith('ppt/slides/slide') and n.endswith('.xml')]
        for n in diapos:
            x = z.read(n).decode('utf-8')
            if 'AlternateContent' in x:
                assert 'mc:Fallback' in x, n


def test_objets_3d_nommes_pour_morph(exemple):
    _, sortie = exemple
    prs = Presentation(sortie)
    for s in prs.slides:
        noms = {sh.name for sh in s.shapes}
        assert {'!!anneau', '!!sphere', '!!cube'} <= noms
