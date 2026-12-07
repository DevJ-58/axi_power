from moteur.nombres import absents, controles, nombres


def test_normalisation():
    assert nombres('1 250 000 FCFA, 12,5 % et 40%') == ['1250000', '12.5', '40']


def test_petits_entiers_exemptes():
    assert controles('3 étapes, 2 raisons, 7 % et 11 cas') == ['7', '11']


def test_repere_ignore():
    assert controles('[ÉTUDIANT-12] a mesuré 45 litres') == ['45']


def test_absents():
    assert absents('Débit de 1250 l et 12.5 %', 'débit : 1 250 litres ; 12,5 % de pertes') == []
    assert absents('Total : 3 000', 'a : 1 000 ; b : 2 000') == ['3 000']


def test_annee_controlee():
    assert absents('En 2019', 'En 2021') == ['2019']


def test_espace_insecable_et_point_final():
    assert nombres('soit 1\u00a0250. Fin') == ['1250']
