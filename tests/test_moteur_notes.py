from moteur.notes import budget, dans_le_budget, mots_pour, poids_total
from moteur.repartition import PartiePlan, Repartition


def rep(trame, diapos, avec_conclusion=True):
    return Repartition(trame, [PartiePlan(['P'], [i], (1, 2), 1000, n) for i, n in enumerate(diapos)],
                       [99] if avec_conclusion else [], 0, None)


def test_budget_exemple_de_la_spec():
    r = rep('courte', [6, 5, 5])
    assert poids_total(r) == 18 and budget(15, r) == 108


def test_budget_trame_complete():
    r = rep('complete', [2] * 6)
    assert poids_total(r) == 12 + 2 + 0.5 + 0.5 + 6 * 0.25
    assert budget(20, r) == round(20 * 130 / 16.5)


def test_mots_par_role():
    assert mots_pour('intercalaire', 100) == 25 and mots_pour('couverture', 100) == 50


def test_dans_le_budget():
    assert not dans_le_budget('mot ' * 49, 100)
    assert dans_le_budget('mot ' * 50, 100) and dans_le_budget('mot ' * 150, 100)
    assert not dans_le_budget('mot ' * 151, 100)
