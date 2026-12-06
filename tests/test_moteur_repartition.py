from extraction.structure import DEBUT, Partie, Structure
from moteur.repartition import repartir, retenues


def structure(*parties):
    """parties : (mots, rôle) ou (mots, rôle, hors_presentation) ; pages 1-2, 3-4, …"""
    liste = []
    for i, p in enumerate(parties):
        mots, role = p[0], p[1]
        hors = p[2] if len(p) > 2 else False
        liste.append(Partie(f'Partie {i}', 1, i * 10, i * 10 + 9, (2 * i + 1, 2 * i + 2), mots, role=role,
                            hors_presentation=hors))
    return Structure('memoire', liste, [])


def test_parties_ecartees():
    s = structure((100, None), (500, 'introduction'), (300, None, True), (0, 'resultats'), (400, 'conclusion'))
    s.parties[0].titre = DEBUT
    assert retenues(s) == ([1], [4])


def test_trame_complete_25():
    s = structure(*[(2000, None)] * 6, (800, 'conclusion'))
    r = repartir(s, 25)
    assert r.trame == 'complete' and r.fixes == 2 + 1 + 1 + 6 + 2 + 1
    assert [p.diapos for p in r.parties] == [2] * 6 and r.ecart is None and r.conclusion == [6]


def test_trame_courte_8():
    s = structure((1000, None), (1000, None), (1000, None), (500, 'conclusion'))
    r = repartir(s, 8)
    assert r.trame == 'courte' and r.fixes == 4
    assert sum(p.diapos for p in r.parties) == 4 and min(p.diapos for p in r.parties) >= 1


def test_sans_conclusion():
    s = structure((1000, None), (1000, None), (1000, None))
    r = repartir(s, 8)
    assert r.fixes == 3 and sum(p.diapos for p in r.parties) == 5 and r.conclusion == []


def test_prorata():
    s = structure((6000, None), (2000, None), (2000, None), (500, 'conclusion'))
    assert [p.diapos for p in repartir(s, 14).parties] == [6, 2, 2]


def test_plafond_et_ecart():
    r = repartir(structure((200, None), (200, None)), 20)
    assert [p.diapos for p in r.parties] == [1, 1]
    assert r.ecart == {'demande': 20, 'possible': r.fixes + 2}


def test_fusion_des_plus_courtes():
    mots = [1000, 100, 1000, 1000, 1000, 1000, 1000, 1000]
    s = structure(*[(m, None) for m in mots], (500, 'conclusion'))
    r = repartir(s, 25)
    assert 2 * len(r.parties) <= 25 - 7 and len(r.parties) == 7
    fusion = r.parties[0]
    assert fusion.indices == [0, 1] and fusion.titres == ['Partie 0', 'Partie 1']
    assert fusion.pages == (1, 4) and fusion.mots == 1100
    assert r.fixes == 2 + 1 + 1 + 7 + 2 + 1 and sum(p.diapos for p in r.parties) == 25 - r.fixes


def test_premiere_partie_fusionnee_avec_la_suivante():
    s = structure((50, None), (1000, None), (1000, None), (1000, None), (1000, None), (500, 'conclusion'))
    r = repartir(s, 8)  # courte : 4 fixes, 4 diapos de contenu pour 5 parties
    assert [p.indices for p in r.parties] == [[0, 1], [2], [3], [4]]


def test_aucune_partie():
    assert repartir(structure((300, None, True), (400, 'conclusion')), 10) is None


def test_partie_reduite_a_un_titre_rejoint_la_suivante():
    s = structure((4, None), (1000, None), (1000, None))
    r = repartir(s, 10)
    assert [p.indices for p in r.parties] == [[0, 1], [2]]


def test_sept_parties_au_plus():
    r = repartir(structure(*[(1000, None)] * 10), 30)
    assert len(r.parties) == 7 and sorted(i for p in r.parties for i in p.indices) == list(range(10))
