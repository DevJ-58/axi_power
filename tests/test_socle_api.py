from fastapi.testclient import TestClient

from serveur.api import creer_app
from serveur.base import creer_moteur, fabrique_sessions


def test_sante_ok(fabrique_test):
    r = TestClient(creer_app(fabrique_test)).get('/api/sante')
    assert r.status_code == 200 and r.json() == {'etat': 'ok', 'base': 'ok'}


def test_sante_base_injoignable():
    morte = fabrique_sessions(creer_moteur('postgresql+psycopg://axi:x@localhost:1/rien', delai_connexion=2))
    r = TestClient(creer_app(morte)).get('/api/sante')
    assert r.status_code == 503 and r.json() == {'etat': 'degrade', 'base': 'injoignable'}


def test_tarifs(fabrique_test):
    r = TestClient(creer_app(fabrique_test)).get('/api/tarifs')
    assert r.status_code == 200
    assert r.json()[0] == {'pages_min': 1, 'pages_max': 20, 'prix': 3000}
    assert len(r.json()) == 4
