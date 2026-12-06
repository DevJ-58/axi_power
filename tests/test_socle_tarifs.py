import pytest

from serveur.tarifs import PagesHorsLimite, prix_pour


@pytest.mark.parametrize('pages, prix', [(1, 3000), (20, 3000), (21, 5000), (50, 5000),
                                         (51, 8000), (100, 8000), (101, 12000), (200, 12000)])
def test_prix_par_tranche(session_test, pages, prix):
    assert prix_pour(session_test, pages) == prix


@pytest.mark.parametrize('pages', [0, -3, 201])
def test_pages_hors_limite(session_test, pages):
    with pytest.raises(PagesHorsLimite, match='de 1 à 200 pages'):
        prix_pour(session_test, pages)
