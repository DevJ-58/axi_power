"""Routes de l'aperçu : images servies, noms refusés, commandes inconnues ou expirées (données fictives)."""
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import update

from serveur.modeles import Commande
from tests.test_apercu import CODE, client, doubles, executer, faire, valider  # noqa: F401  (fixtures)

ROUTES_POST = ('autre-version', 'modifier', 'reessayer')


@pytest.fixture
def pret(client, faire, fabrique_test, doubles):
    faire()
    valider(client)
    executer(fabrique_test)
    return client


def test_image_servie_en_jpeg(pret):
    r = pret.get(f'/api/commandes/{CODE}/apercu/1.jpg')
    assert r.status_code == 200 and r.headers['content-type'] == 'image/jpeg' and r.content == b'jpg'


@pytest.mark.parametrize('nom', ['0.jpg', '99.jpg', '1.png', '..%2F1.jpg', '1.jpg.pptx', 'soutenance.pptx',
                                 '01.jpg', 'finale.json'])
def test_noms_refuses(pret, nom):
    assert pret.get(f'/api/commandes/{CODE}/apercu/{nom}').status_code == 404


def test_aucune_route_ne_sert_le_pptx(pret):
    chemins = [r.path for r in pret.app.routes if hasattr(r, 'path')]
    assert not any('pptx' in c for c in chemins)
    e = pret.get(f'/api/commandes/{CODE}/apercu').json()
    assert all(i['url'].split('?')[0].endswith('.jpg') for i in e['images'])


def test_code_inconnu_404_partout(pret):
    autre = 'AXI-NONE-NONE-NONE'
    assert pret.get(f'/api/commandes/{autre}/apercu').status_code == 404
    assert pret.get(f'/api/commandes/{autre}/apercu/1.jpg').status_code == 404
    for r in ROUTES_POST:
        assert pret.post(f'/api/commandes/{autre}/apercu/{r}').status_code == 404


def test_commande_expiree_404_partout(pret, fabrique_test):
    with fabrique_test() as s:
        s.execute(update(Commande).values(expiration=datetime.now(UTC) - timedelta(minutes=1)))
        s.commit()
    assert pret.get(f'/api/commandes/{CODE}/apercu').status_code == 404
    assert pret.get(f'/api/commandes/{CODE}/apercu/1.jpg').status_code == 404
    for r in ROUTES_POST:
        assert pret.post(f'/api/commandes/{CODE}/apercu/{r}').status_code == 404


def test_image_absente_avant_l_aperçu(client, faire):
    faire()
    assert client.get(f'/api/commandes/{CODE}/apercu/1.jpg').status_code == 404
    assert client.get(f'/api/commandes/{CODE}/apercu').json()['etat'] == 'plan'
