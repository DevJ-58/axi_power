from extraction.modele import Bloc, DocumentExtrait
from moteur.fixes import SCHEMA_FIXES, consigne_fixes, entree_fixes, verifier_fixes

DOC = DocumentExtrait('docx', 1, [Bloc(0, 'paragraphe', 1, 'Le canal perd 40 % de son eau.')],
                      ['Le canal perd 40 % de son eau.'])
PLAN = {'parties': [{'titre': 'Le terrain', 'accroche': 'a', 'diapos': [{'titre': 'Le canal fuit', 'pages': [1]}]},
                    {'titre': 'La mesure', 'accroche': 'b', 'diapos': [{'titre': 'On mesure', 'pages': [1]}]}],
        'conclusion': {'phrase': 'Chaque goutte compte.', 'bilan': ['b'], 'perspectives': []}}
MOTS = {'couverture': 10, 'sommaire': 10, 'intercalaire': 4, 'conclusion': 20}


def mots(n):
    return ' '.join(['dire'] * n)


def bonne(**k):
    return {'couverture': mots(10), 'sommaire': mots(10), 'intercalaires': [mots(4), mots(4)],
            'conclusion': mots(20), **k}


def test_fixes_juste_acceptee():
    assert verifier_fixes(PLAN, DOC, MOTS)(bonne()) is None
    assert set(SCHEMA_FIXES['required']) == {'couverture', 'sommaire', 'intercalaires', 'conclusion'}


def test_fixes_intercalaires_comptes():
    assert verifier_fixes(PLAN, DOC, MOTS)(bonne(intercalaires=[mots(4)]))
    # trame courte : pas d'intercalaire, donc aucune note d'intercalaire
    courte = {**MOTS, 'intercalaire': 0}
    assert verifier_fixes(PLAN, DOC, courte)(bonne(intercalaires=[])) is None
    assert verifier_fixes(PLAN, DOC, courte)(bonne())


def test_fixes_sans_conclusion():
    sans = {**MOTS, 'conclusion': 0}
    plan = {**PLAN, 'conclusion': {}}
    assert verifier_fixes(plan, DOC, sans)(bonne(conclusion='')) is None
    assert verifier_fixes(plan, DOC, sans)(bonne())


def test_fixes_budget_et_chiffres():
    assert verifier_fixes(PLAN, DOC, MOTS)(bonne(couverture=mots(2)))
    v = verifier_fixes(PLAN, DOC, MOTS)
    avec_40 = bonne(sommaire=mots(8) + ' 40 %')
    assert v(avec_40) is None  # 40 % est dans le document
    faux = bonne(sommaire=mots(8) + ' 75 %')
    v = verifier_fixes(PLAN, DOC, MOTS)
    assert v(faux, 1) and v(faux, 2) and v(faux, 3) is None  # redemandé 2 fois, toléré au 3e


def test_entree_et_consigne():
    entree = entree_fixes(PLAN, 'fr')
    assert 'Le canal fuit' in entree and 'Chaque goutte compte.' in entree
    assert '10 mots' in consigne_fixes('fr', MOTS) and 'anglais' in consigne_fixes('en', MOTS)
