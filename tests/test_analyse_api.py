"""La route de suivi de l'analyse et le choix « Continuer avec N diapos » (données fictives)."""
import json
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from serveur.api import creer_app
from serveur.file_taches import ajouter_tache
from serveur.modeles import Commande, EtatTache, Fichier, StatutCommande, Tache

CODE = 'AXI-TEST-SUIV-0001'


@pytest.fixture
def client(fabrique_test, tmp_path):
    return TestClient(creer_app(fabrique_test, tmp_path / 'donnees'))


@pytest.fixture
def faire(fabrique_test, tmp_path):
    """Crée une commande en analyse ; analyse et partiel sont des dict écrits en fichiers (ou du texte brut)."""
    def faire(code=CODE, statut=StatutCommande.en_analyse, analyse=None, partiel=None, **champs):
        with fabrique_test() as s:
            c = Commande(code=code, statut=statut, expiration=datetime.now(UTC) + timedelta(days=7), pages=34,
                         prix=3000, nb_diapos=20, whatsapp='+2250700000000', **champs)
            s.add(c)
            s.flush()
            for role, contenu in (('analyse', analyse), ('analyse_partiel', partiel)):
                if contenu is not None:
                    chemin = tmp_path / f'{code}-{role}.json'
                    chemin.write_text(contenu if isinstance(contenu, str) else json.dumps(contenu), encoding='utf-8')
                    s.add(Fichier(commande_id=c.id, role=role, chemin=str(chemin),
                                  supprimer_le=datetime.now(UTC) + timedelta(days=7)))
            s.commit()
            return c.id
    return faire


def lire(client, code=CODE):
    return client.get(f'/api/commandes/{code}/analyse')


def test_en_cours_sans_partiel(client, faire):
    faire()
    r = lire(client).json()
    assert r['etat'] == 'en_cours' and r['code'] == CODE and len(r['etapes']) == 5
    assert [e['statut'] for e in r['etapes']] == ['fait', 'cours', 'attente', 'attente', 'attente']
    assert r['etapes'][0]['detail'] == '34 pages'


def test_en_cours_resume(client, faire):
    faire(partiel={'avancement': {'etape': 'resume', 'fait': 2, 'total': 4, 'parties': 3}})
    e = lire(client).json()['etapes']
    assert [x['statut'] for x in e] == ['fait', 'fait', 'cours', 'attente', 'attente']
    assert e[1]['detail'] == '3 parties trouvées' and (e[2]['fait'], e[2]['total']) == (2, 4)


def test_en_cours_diapos(client, faire):
    faire(partiel={'avancement': {'etape': 'diapos', 'fait': 1, 'total': 4, 'parties': 3}})
    e = lire(client).json()['etapes']
    assert [x['statut'] for x in e] == ['fait', 'fait', 'fait', 'fait', 'cours'] and e[4]['detail'] == '1 sur 4'


def test_partiel_illisible(client, faire):
    faire(partiel='{"avancem')
    assert lire(client).json()['etat'] == 'en_cours'


def test_file(client, faire, fabrique_test):
    avant = datetime.now(UTC) - timedelta(minutes=30)
    faire(code='AXI-TEST-SUIV-0000', en_file_depuis=avant - timedelta(minutes=5))
    ident = faire(en_file_depuis=avant)
    with fabrique_test() as s:
        ajouter_tache(s, 'analyser', commande_id=ident, executer_apres=datetime.now(UTC) + timedelta(minutes=15))
        s.commit()
    r = lire(client).json()
    assert r['etat'] == 'file' and r['position'] == 2 and r['prochain_essai']


def test_ecart_trop_pauvre_echec_pret(client, faire):
    faire(analyse={'en_attente': 'ecart', 'ecart': {'demande': 20, 'possible': 14}, 'table': {'[ÉTUDIANT-1]': 'Awa'}})
    r = lire(client).json()
    assert r['etat'] == 'ecart' and r['ecart'] == {'demande': 20, 'possible': 14}
    assert 'Awa' not in json.dumps(r) and 'chemin' not in json.dumps(r)
    faire(code='AXI-TEST-SUIV-0002', analyse={'trop_pauvre': True})
    assert lire(client, 'AXI-TEST-SUIV-0002').json()['etat'] == 'trop_pauvre'
    faire(code='AXI-TEST-SUIV-0003', statut=StatutCommande.echec, refus='analyse')
    assert lire(client, 'AXI-TEST-SUIV-0003').json()['etat'] == 'echec'
    faire(code='AXI-TEST-SUIV-0004', statut=StatutCommande.plan_pret)
    assert lire(client, 'AXI-TEST-SUIV-0004').json()['etat'] == 'pret'


def test_introuvable_ou_expiree(client, faire, fabrique_test):
    assert lire(client, 'AXI-NONE-NONE-NONE').status_code == 404
    ident = faire()
    with fabrique_test() as s:
        s.get(Commande, ident).expiration = datetime.now(UTC) - timedelta(minutes=1)
        s.commit()
    assert lire(client).status_code == 404


def test_continuer_une_seule_fois(client, faire, fabrique_test):
    ident = faire(analyse={'en_attente': 'ecart', 'ecart': {'demande': 20, 'possible': 14}})
    assert client.post(f'/api/commandes/{CODE}/analyse/continuer').status_code == 200
    r = client.post(f'/api/commandes/{CODE}/analyse/continuer')
    assert r.status_code == 409 and r.json()['message']
    with fabrique_test() as s:
        taches = s.scalars(select(Tache).where(Tache.commande_id == ident, Tache.etat == EtatTache.attente)).all()
        assert len(taches) == 1
    assert lire(client).json()['etat'] == 'en_cours'
    assert client.post('/api/commandes/AXI-NONE-NONE-NONE/analyse/continuer').status_code == 404


def test_trop_pauvre_en_echec_reste_trop_pauvre(client, faire):
    faire(statut=StatutCommande.echec, refus='trop_pauvre')
    assert lire(client).json()['etat'] == 'trop_pauvre'


def test_abandonner_l_ecart(client, faire, fabrique_test):
    ident = faire(analyse={'en_attente': 'ecart', 'ecart': {'demande': 20, 'possible': 14}})
    assert client.post(f'/api/commandes/{CODE}/analyse/abandonner').status_code == 200
    with fabrique_test() as s:
        c = s.get(Commande, ident)
        assert c.statut == StatutCommande.echec and c.refus == 'abandon'  # ne compte plus dans la limite
    assert client.post(f'/api/commandes/{CODE}/analyse/abandonner').status_code == 409


def test_continuer_ne_reste_pas_bloque(client, faire, fabrique_test):
    import time
    ident = faire(analyse={'en_attente': 'ecart', 'ecart': {'demande': 20, 'possible': 14}})
    with fabrique_test() as autre:  # le travailleur tient la commande pendant un appel à l'IA
        autre.scalar(select(Commande).where(Commande.id == ident).with_for_update())
        debut = time.monotonic()
        r = client.post(f'/api/commandes/{CODE}/analyse/continuer')
        assert r.status_code == 409 and time.monotonic() - debut < 5


def test_sans_titres(client, faire):
    faire(statut=StatutCommande.echec, refus='sans_titres')
    assert lire(client).json()['etat'] == 'sans_titres'
    faire(code='AXI-TEST-SUIV-0005', analyse={'sans_titres': True})
    assert lire(client, 'AXI-TEST-SUIV-0005').json()['etat'] == 'sans_titres'
