from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from serveur.api import creer_app
from serveur.modeles import Commande, StatutCommande

CODE = 'AXI-2345-6789-ABCD'
BON = {'template': 'seve', 'palette': 'bleu', 'nb_diapos': 20, 'consentement_ia': True}
URL = f'/api/commandes/{CODE}/style'


@pytest.fixture
def client(fabrique_test, tmp_path):
    return TestClient(creer_app(fabrique_test, tmp_path / 'donnees'))


def fabriquer(fabrique, **valeurs):
    """Une commande comme après l'écran 2 : lue, avec pages, prix et informations."""
    base = dict(code=CODE, statut=StatutCommande.creee, pages=34, prix=5000, nom_fichier='memoire.pdf',
                taille=1000, expiration=datetime.now(UTC) + timedelta(days=7), whatsapp='+2250700000000')
    with fabrique() as s:
        s.add(Commande(**{**base, **valeurs}))
        s.commit()


@pytest.fixture
def commande_prete(fabrique_test):
    fabriquer(fabrique_test)


def style_en_base(fabrique):
    with fabrique() as s:
        c = s.scalar(select(Commande).where(Commande.code == CODE))
        return c.template, c.palette, c.nb_diapos


def test_style_enregistre(client, commande_prete, fabrique_test):
    r = client.put(URL, json=BON)
    assert r.status_code == 200 and r.json() == {'enregistre': True}
    assert style_en_base(fabrique_test) == ('seve', 'bleu', 20)


@pytest.mark.parametrize('champ, valeur, message', [
    ('template', 'xyz', 'Choisis un template.'),
    ('template', None, 'Choisis un template.'),
    ('template', 'monolithe', 'Ce template arrive bientôt.'),
    ('template', 'orbite', 'Ce template arrive bientôt.'),
    ('palette', 'rose', 'Choisis une palette.'),
    ('palette', ['rouge'], 'Choisis une palette.'),
    ('palette', {}, 'Choisis une palette.'),
    ('template', ['seve'], 'Choisis un template.'),
    ('template', {}, 'Choisis un template.'),
    ('nb_diapos', '1' * 5000, 'Choisis entre 8 et 30 diapos.'),
    ('nb_diapos', 7, 'Choisis entre 8 et 30 diapos.'),
    ('nb_diapos', 31, 'Choisis entre 8 et 30 diapos.'),
    ('nb_diapos', '20.5', 'Choisis entre 8 et 30 diapos.'),
    ('nb_diapos', 20.5, 'Choisis entre 8 et 30 diapos.'),
    ('nb_diapos', 'abc', 'Choisis entre 8 et 30 diapos.'),
    ('nb_diapos', None, 'Choisis entre 8 et 30 diapos.'),
    ('nb_diapos', True, 'Choisis entre 8 et 30 diapos.'),
])
def test_erreurs_champ_par_champ(client, commande_prete, fabrique_test, champ, valeur, message):
    r = client.put(URL, json={**BON, champ: valeur})
    assert r.status_code == 422 and r.json() == {'erreurs': {champ: message}}
    assert style_en_base(fabrique_test) == (None, None, None)


def test_nombre_en_texte_accepte(client, commande_prete, fabrique_test):
    assert client.put(URL, json={**BON, 'nb_diapos': '12'}).status_code == 200
    assert style_en_base(fabrique_test)[2] == 12


@pytest.mark.parametrize('corps', [b'[1, 2]', b'"texte"', b'pas du json', b''])
def test_corps_pas_un_objet(client, commande_prete, corps):
    r = client.put(URL, content=corps, headers={'content-type': 'application/json'})
    assert r.status_code == 422 and 'erreurs' in r.json()


def test_sans_informations(client, fabrique_test):
    fabriquer(fabrique_test, whatsapp=None)
    r = client.put(URL, json=BON)
    assert r.status_code == 409 and r.json() == {'message': "Remplis d'abord tes informations. Reviens à l'étape 2."}


@pytest.mark.parametrize('valeurs, message', [
    ({'pages': None, 'prix': None}, "Ton document n'est pas encore prêt. Reviens à l'étape 1."),
    ({'statut': StatutCommande.en_analyse}, 'Ton analyse a commencé : tes informations ne peuvent plus changer.'),
    ({'expiration': datetime.now(UTC) - timedelta(minutes=1)},
     'Cette commande a expiré. Recommence en envoyant ton document.'),
])
def test_commande_fermee(client, fabrique_test, valeurs, message):
    fabriquer(fabrique_test, **valeurs)
    r = client.put(URL, json={**BON, 'nb_diapos': 99})  # fermée passe avant les erreurs de champs
    assert r.status_code == 409 and r.json() == {'message': message}


def test_code_inconnu(client):
    r = client.put('/api/commandes/AXI-ZZZZ-ZZZZ-ZZZZ/style', json=BON)
    assert r.status_code == 404 and r.json() == {'message': 'Commande introuvable.'}


def test_palettes():
    from serveur.style import PALETTES
    assert PALETTES == {
        'rouge': {'fond': '#FFFFFF', 'principal': '#C8121F', 'fonce': '#141010'},
        'vert': {'fond': '#FFFFFF', 'principal': '#0A9D52', 'fonce': '#06331D'},
        'bleu': {'fond': '#FFFFFF', 'principal': '#2F4BD8', 'fonce': '#0E1630'},
    }


@pytest.mark.parametrize('valeur', [None, False, 'true', 1])
def test_consentement_obligatoire(client, commande_prete, fabrique_test, valeur):
    corps = {**BON, 'consentement_ia': valeur} if valeur is not None else {k: v for k, v in BON.items()
                                                                         if k != 'consentement_ia'}
    r = client.put(URL, json=corps)
    assert r.status_code == 422 and r.json() == {'erreurs': {'consentement_ia': "Coche la case pour lancer l'analyse."}}
    with fabrique_test() as s:
        assert s.scalar(select(Commande.consentement_ia_le).where(Commande.code == CODE)) is None


def test_consentement_date_enregistree(client, commande_prete, fabrique_test):
    avant = datetime.now(UTC)
    assert client.put(URL, json=BON).status_code == 200
    with fabrique_test() as s:
        quand = s.scalar(select(Commande.consentement_ia_le).where(Commande.code == CODE))
    assert quand is not None and avant - timedelta(seconds=5) <= quand <= datetime.now(UTC) + timedelta(seconds=5)


def taches_analyse(fabrique):
    from serveur.modeles import EtatTache, Tache
    with fabrique() as s:
        c = s.scalar(select(Commande).where(Commande.code == CODE))
        return c.statut, [t.etat for t in s.scalars(select(Tache).where(
            Tache.commande_id == c.id, Tache.type == 'analyser'))], EtatTache


def test_style_lance_l_analyse(client, commande_prete, fabrique_test):
    assert client.put(URL, json=BON).status_code == 200
    statut, etats, EtatTache = taches_analyse(fabrique_test)
    assert statut == StatutCommande.en_analyse and etats == [EtatTache.attente]


def test_second_put_refuse_sans_doublon(client, commande_prete, fabrique_test):
    client.put(URL, json=BON)
    assert client.put(URL, json=BON).status_code == 409
    assert len(taches_analyse(fabrique_test)[1]) == 1


def autre(fabrique, code, statut, expire=False):
    fabriquer(fabrique, code=code, statut=statut,
              expiration=datetime.now(UTC) + (timedelta(minutes=-1) if expire else timedelta(days=7)))


def test_limite_deux_analyses_non_payees(client, commande_prete, fabrique_test):
    autre(fabrique_test, 'AXI-2345-6789-AAAA', StatutCommande.en_analyse)
    autre(fabrique_test, 'AXI-2345-6789-AAAB', StatutCommande.plan_pret)
    r = client.put(URL, json=BON)
    assert r.status_code == 409 and '2 analyses non payées' in r.json()['message']


def test_limite_ignore_payees_expirees_et_echecs(client, commande_prete, fabrique_test):
    autre(fabrique_test, 'AXI-2345-6789-AAAA', StatutCommande.en_analyse)
    autre(fabrique_test, 'AXI-2345-6789-AAAB', StatutCommande.payee)
    autre(fabrique_test, 'AXI-2345-6789-AAAC', StatutCommande.echec)
    autre(fabrique_test, 'AXI-2345-6789-AAAD', StatutCommande.plan_pret, expire=True)
    autre(fabrique_test, 'AXI-2345-6789-AAAE', StatutCommande.creee)
    assert client.put(URL, json=BON).status_code == 200
