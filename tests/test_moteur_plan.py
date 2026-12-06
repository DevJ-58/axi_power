import json

from moteur.plan import SCHEMA_PLAN, assembler, consigne_plan, entree_plan, verifier_plan
from moteur.repartition import PartiePlan, Repartition


def rep(conclusion=(5,)):
    return Repartition('courte', [PartiePlan(['Méthode'], [1], (2, 9), 3000, 3),
                                  PartiePlan(['Résultats', 'Discussion'], [2, 3], (10, 20), 2000, 2)],
                       list(conclusion), 4, None)


RESUMES = {1: {'idees': [{'texte': 'Idée méthode', 'pages': [3]}], 'chiffres': []},
           2: {'idees': [{'texte': 'Idée résultats', 'pages': [12]}], 'chiffres': []},
           3: {'idees': [{'texte': 'Idée discussion', 'pages': [18]}], 'chiffres': []},
           4: {'idees': [{'texte': 'Idée écartée', 'pages': [30]}], 'chiffres': []},
           5: {'idees': [{'texte': 'Idée conclusion', 'pages': [21]}], 'chiffres': []}}


def plan_juste():
    return {'parties': [{'titre': 'On a mesuré', 'accroche': 'a', 'diapos': [
                {'titre': 't1', 'pages': [3]}, {'titre': 't2', 'pages': [4]}, {'titre': 't3', 'pages': [2, 9]}]},
                        {'titre': 'Ça marche', 'accroche': 'b', 'diapos': [
                {'titre': 't4', 'pages': [12]}, {'titre': 't5', 'pages': [18]}]}],
            'conclusion': {'phrase': 'Fin.', 'bilan': ['b1'], 'perspectives': ['p1']}}


def test_entree_plan_contient_les_budgets():
    entree = json.loads(entree_plan(rep(), RESUMES, 'fr', 'memoire'))
    assert [p['diapos'] for p in entree['parties']] == [3, 2]
    assert entree['parties'][1]['idees'] == [{'texte': 'Idée résultats', 'pages': [12]},
                                             {'texte': 'Idée discussion', 'pages': [18]}]
    assert entree['conclusion']['idees'][0]['texte'] == 'Idée conclusion'
    assert 'Idée écartée' not in json.dumps(entree, ensure_ascii=False)


def test_verifier_plan():
    v = verifier_plan(rep())
    assert v(plan_juste()) is None
    p = plan_juste()
    p['parties'].append(p['parties'][0])
    assert v(p)  # une partie en trop
    p = plan_juste()
    p['parties'][0]['diapos'].pop()
    assert v(p)  # 2 diapos au lieu de 3
    p = plan_juste()
    p['parties'][0]['diapos'][0]['pages'] = [40]
    assert v(p)  # page hors de la partie
    p = plan_juste()
    p['parties'][1]['diapos'][0]['titre'] = ' '
    assert v(p)  # titre vide


def test_consigne_langue():
    assert 'anglais' in consigne_plan('en') and 'français' in consigne_plan('fr')


def test_schema_plan():
    assert SCHEMA_PLAN['required'] == ['parties', 'conclusion']


def test_assembler():
    plan = assembler(rep(), plan_juste())
    assert plan['parties'][1]['titres_document'] == ['Résultats', 'Discussion']
    assert plan['parties'][1]['pages'] == [10, 20] and plan['conclusion']['phrase'] == 'Fin.'
    assert assembler(rep(conclusion=()), plan_juste())['conclusion'] == {}


def test_trame_complete_conclusion_en_deux_diapos():
    complete = Repartition('complete', rep().parties, [5], 11, None)
    p = plan_juste()
    p['conclusion'] = {'phrase': 'Fin.', 'bilan': [], 'perspectives': []}
    assert verifier_plan(complete)(p)  # sans bilan ni perspectives, une diapo de conclusion manquerait
    assert verifier_plan(complete)(plan_juste()) is None
