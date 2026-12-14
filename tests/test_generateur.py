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


# ───────────── morceau 3c : version, trame courte, notes fixes ─────────────
from generateur.construire import planifier as plan_diapos  # noqa: E402


def _mises(data, version):
    return tuple(e.get('mise', e['typ']) for e in plan_diapos(data, version=version))


def test_versions_donnent_des_mises_en_page_differentes():
    data = charger(EXEMPLE)
    assert len({_mises(data, v) for v in (0, 1, 2)}) == 3


def test_version_0_inchangee():
    data = charger(EXEMPLE)
    assert _mises(data, 0) == tuple(e.get('mise', e['typ']) for e in plan_diapos(data))


def test_trame_courte_sans_ouverture_ni_intercalaire():
    data = charger(EXEMPLE)
    data['trame'] = 'courte'
    typs = [e['typ'] for e in plan_diapos(data)]
    assert not {'graine', 'deploiement', 'intercalaire'} & set(typs)
    assert typs[:2] == ['couverture', 'sommaire'] and typs[-1] == 'merci'
    assert typs.count('conclusion') + typs.count('bilan') == 1


def test_trame_courte_construite(tmp_path):
    data = json.load(open(EXEMPLE, encoding='utf-8'))
    data['trame'] = 'courte'
    # écrit à côté de l'exemple : ses images et vidéos sont en chemins relatifs
    chemin = os.path.join(os.path.dirname(EXEMPLE), '_courte_test.json')
    try:
        with open(chemin, 'w', encoding='utf-8') as g:
            json.dump(data, g)
        rapport = construire(chemin, str(tmp_path / 'courte.pptx'))
    finally:
        os.remove(chemin)
    assert rapport['ok'], rapport['texte']


def test_notes_fixes_dans_les_notes(tmp_path):
    data = json.load(open(EXEMPLE, encoding='utf-8'))
    data['notes_fixes'] = {'couverture': 'Note couverture', 'sommaire': 'Note sommaire',
                           'intercalaires': ['Note partie 1'] + [''] * (len(data['parties']) - 1)}
    chemin = os.path.join(os.path.dirname(EXEMPLE), '_notes_test.json')
    try:
        with open(chemin, 'w', encoding='utf-8') as g:
            json.dump(data, g)
        construire(chemin, str(tmp_path / 'notes.pptx'))
    finally:
        os.remove(chemin)
    notes = [s.notes_slide.notes_text_frame.text if s.has_notes_slide else '' for s in Presentation(tmp_path / 'notes.pptx').slides]
    # trame complète : 2 d'ouverture, couverture (3), sommaire (4), 1er intercalaire (5)
    assert 'Note couverture' in notes[2] and 'Note sommaire' in notes[3] and 'Note partie 1' in notes[4]


# ───────────── morceau 3c : texte trop long rattaché au plan ─────────────
from generateur.construire import TexteTropLongPlan  # noqa: E402

LONG = 'Un texte beaucoup trop long pour tenir dans sa place ' * 20


def _avec_ids(data):
    n = 0
    for p in data['parties']:
        for x in p['diapos']:
            n += 1
            x['id'] = f'd{n}'
    return data


def _construire_modifie(tmp_path, modifier):
    data = _avec_ids(json.load(open(EXEMPLE, encoding='utf-8')))
    modifier(data)
    chemin = os.path.join(os.path.dirname(EXEMPLE), '_trop_long_test.json')
    try:
        with open(chemin, 'w', encoding='utf-8') as g:
            json.dump(data, g)
        return construire(chemin, str(tmp_path / 'x.pptx'))
    finally:
        os.remove(chemin)


def _diapo(data, typ):
    return next(x for p in data['parties'] for x in p['diapos'] if x['type'] == typ)


def test_diapo_trop_longue_nomme_son_id(tmp_path):
    def modifier(data):
        t = _diapo(data, 'tableau')
        t['lignes'][1][0] = LONG
        modifier.ident = t['id']
    with pytest.raises(TexteTropLongPlan) as e:
        _construire_modifie(tmp_path, modifier)
    assert e.value.ident == modifier.ident


def test_points_cles_coupes_gardent_leur_id():
    data = _avec_ids(charger(EXEMPLE))
    x = _diapo(data, 'points_cles')
    x['puces'] = [{'titre': f'Point {i}', 'texte': 'Texte court'} for i in range(6)]
    morceaux = [e for e in plan_diapos(data) if e.get('ident') == x['id']]
    assert len(morceaux) == 2


def test_titre_de_partie_trop_long(tmp_path):
    def modifier(data):
        data['parties'][0]['titre'] = LONG
    with pytest.raises(TexteTropLongPlan) as e:
        _construire_modifie(tmp_path, modifier)
    assert e.value.ident in ('partie:0', 'sommaire')


def test_couverture_trop_longue(tmp_path):
    def modifier(data):
        data['meta']['titre'] = LONG * 3
    with pytest.raises(TexteTropLongPlan) as e:
        _construire_modifie(tmp_path, modifier)
    assert e.value.ident == 'couverture'


def test_couverture_reduit_un_theme_long(tmp_path):
    # 90 caractères (la limite de l'écran 2) en mots longs : tient grâce au second essai plus petit
    def modifier(data):
        data['meta']['titre'] = ('Mmmmmmmm ' * 30)[:84]  # trop long à 28 pt, tient à 22 pt
    assert _construire_modifie(tmp_path, modifier)['ok']
