"""Écran Suivi : retrouver sa commande avec le code et le numéro WhatsApp (données fictives)."""
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from serveur.api import creer_app
from serveur.modeles import Commande, StatutCommande
from serveur.suivi import MESSAGE_INTROUVABLE

CODE = 'AXI-TEST-RETR-0001'
NUMERO = '+2250700000000'


@pytest.fixture
def client(fabrique_test, tmp_path):
    return TestClient(creer_app(fabrique_test, tmp_path / 'donnees'))


@pytest.fixture
def faire(fabrique_test):
    def faire(statut=StatutCommande.creee, whatsapp=NUMERO, jours=7):
        with fabrique_test() as s:
            s.add(Commande(code=CODE, statut=statut, whatsapp=whatsapp,
                           expiration=datetime.now(UTC) + timedelta(days=jours)))
            s.commit()
    return faire


def retrouver(client, code=CODE, whatsapp='07 00 00 00 00'):
    return client.post('/api/suivi', json={'code': code, 'whatsapp': whatsapp})


@pytest.mark.parametrize('statut, ecran', [
    (StatutCommande.creee, 'style'), (StatutCommande.en_analyse, 'analyse'), (StatutCommande.echec, 'analyse'),
    (StatutCommande.plan_pret, 'plan'), (StatutCommande.apercu_pret, 'apercu'), (StatutCommande.payee, 'apercu')])
def test_reprend_a_la_bonne_etape(client, faire, statut, ecran):
    faire(statut)
    r = retrouver(client)
    assert r.status_code == 200 and r.json() == {'code': CODE, 'ecran': ecran}


def test_code_tape_librement(client, faire):
    faire()
    assert retrouver(client, code=' axi test retr 0001 ', whatsapp='+225 07-00-00-00-00').json()['code'] == CODE


@pytest.mark.parametrize('cas', ['mauvais_numero', 'mauvais_code', 'expiree', 'statut_expiree', 'sans_numero',
                                 'vide'])
def test_refus_toujours_le_meme_message(client, faire, cas):
    faire(statut=StatutCommande.expiree if cas == 'statut_expiree' else StatutCommande.creee,
          whatsapp=None if cas == 'sans_numero' else NUMERO, jours=-1 if cas == 'expiree' else 7)
    r = {'mauvais_numero': lambda: retrouver(client, whatsapp='0500000000'),
         'mauvais_code': lambda: retrouver(client, code='AXI-TEST-RETR-0002'),
         'vide': lambda: client.post('/api/suivi', json={})}.get(cas, lambda: retrouver(client))()
    assert r.status_code == 404 and r.json() == {'message': MESSAGE_INTROUVABLE}


def test_corps_invalide(client):
    r = client.post('/api/suivi', json=['x'])
    assert r.status_code in (400, 404, 422)
