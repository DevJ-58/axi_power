import io
import re
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from extraction.verifier import TAILLE_MAX
from serveur.api import creer_app
from serveur.modeles import Commande, EtatTache, Fichier, Tache
from tests.fabrique_docs import faire_pdf

MOTIF = r'AXI-[23456789A-HJ-NP-Z]{4}-[23456789A-HJ-NP-Z]{4}-[23456789A-HJ-NP-Z]{4}'


@pytest.fixture
def client(fabrique_test, tmp_path):
    return TestClient(creer_app(fabrique_test, tmp_path / 'donnees'))


@pytest.fixture
def pdf(tmp_path):
    return faire_pdf(tmp_path / 'memoire.pdf', [[('titre1', 'Introduction'), ('para', 'Texte du mémoire.')]]).read_bytes()


def envoyer(client, contenu, nom='memoire.pdf'):
    return client.post('/api/commandes', files={'fichier': (nom, io.BytesIO(contenu), 'application/octet-stream')})


def test_envoi_pdf_accepte(client, pdf, tmp_path, fabrique_test):
    r = envoyer(client, pdf)
    assert r.status_code == 201 and re.fullmatch(MOTIF, r.json()['code'])
    code = r.json()['code']
    assert (tmp_path / 'donnees' / 'commandes' / code / 'source.pdf').read_bytes() == pdf
    with fabrique_test() as s:
        c = s.scalar(select(Commande).where(Commande.code == code))
        assert c.statut.value == 'creee' and c.nom_fichier == 'memoire.pdf' and c.taille == len(pdf)
        f = s.scalar(select(Fichier).where(Fichier.commande_id == c.id))
        assert f.role == 'source' and abs(f.supprimer_le - (datetime.now(UTC) + timedelta(days=7))) < timedelta(minutes=5)
        t = s.scalar(select(Tache).where(Tache.commande_id == c.id))
        assert t.type == 'lire_document' and t.donnees['source'].endswith('source.pdf')


def test_envoi_etat_lecture_sans_chemin(client, pdf):
    code = envoyer(client, pdf).json()['code']
    r = client.get(f'/api/commandes/{code}/envoi')
    assert r.status_code == 200
    assert r.json() == {'etat': 'lecture', 'nom_fichier': 'memoire.pdf', 'taille': len(pdf)}


def test_envoi_trop_gros(client, tmp_path, fabrique_test):
    r = envoyer(client, b'%PDF-1.4\n' + b'0' * TAILLE_MAX)
    assert r.status_code == 413 and r.json()['raison'] == 'taille' and '25 Mo' in r.json()['message']
    assert not any((tmp_path / 'donnees').rglob('*.*'))
    with fabrique_test() as s:
        assert s.scalar(select(func.count(Commande.id))) == 0


def test_envoi_mauvais_type(client, tmp_path, fabrique_test):
    r = envoyer(client, b'bonjour', 'faux.pdf')
    assert r.status_code == 422 and r.json()['raison'] == 'type' and r.json()['message']
    assert not any((tmp_path / 'donnees').rglob('*.*'))
    with fabrique_test() as s:
        assert s.scalar(select(func.count(Commande.id))) == 0


def test_nom_de_fichier_nettoye(client, pdf):
    code = envoyer(client, pdf, '../../etc/x.pdf').json()['code']
    assert client.get(f'/api/commandes/{code}/envoi').json()['nom_fichier'] == 'x.pdf'
    code = envoyer(client, pdf, r'C:\Users\moi\Mon mémoire.pdf').json()['code']
    assert client.get(f'/api/commandes/{code}/envoi').json()['nom_fichier'] == 'Mon mémoire.pdf'


def test_code_inconnu(client):
    r = client.get('/api/commandes/AXI-2222-2222-2222/envoi')
    assert r.status_code == 404 and r.json() == {'message': 'Commande introuvable.'}


def test_etat_pret_refuse_echec(client, pdf, fabrique_test):
    code = envoyer(client, pdf).json()['code']
    url = f'/api/commandes/{code}/envoi'
    with fabrique_test() as s:
        c = s.scalar(select(Commande).where(Commande.code == code))
        c.pages, c.prix = 34, 5000
        s.scalar(select(Tache).where(Tache.commande_id == c.id)).etat = EtatTache.faite
        s.commit()
    j = client.get(url).json()
    assert j['etat'] == 'pret' and j['pages'] == 34 and j['prix'] == 5000 and len(j['tarifs']) == 4
    with fabrique_test() as s:
        c = s.scalar(select(Commande).where(Commande.code == code))
        c.refus = 'scanne'
        s.commit()
    j = client.get(url).json()
    assert j['etat'] == 'refuse' and j['raison'] == 'scanne' and 'photos de pages' in j['message']
    with fabrique_test() as s:
        c = s.scalar(select(Commande).where(Commande.code == code))
        c.refus, c.pages, c.prix = None, None, None
        s.scalar(select(Tache).where(Tache.commande_id == c.id)).etat = EtatTache.echec
        s.commit()
    j = client.get(url).json()
    assert j['etat'] == 'echec' and 'Réessaie' in j['message']
    assert 'source' not in str(j) and 'donnees' not in str(j)


def test_lecture_arretee_a_25_mo_sans_taille_annoncee(session_test, tmp_path):
    from extraction.refus import FichierRefuse
    from serveur.envois import enregistrer_envoi

    class Flux:  # un envoi sans longueur annoncée, qui ne s'arrête jamais
        lu = 0

        def read(self, n):
            self.lu += n
            return b'%PDF' + b'0' * (n - 4)
    flux = Flux()
    with pytest.raises(FichierRefuse) as e:
        enregistrer_envoi(session_test, tmp_path / 'd', 'x.pdf', flux)
    assert e.value.raison == 'taille' and flux.lu <= TAILLE_MAX + 2 * (1 << 20)
    assert not any((tmp_path / 'd').rglob('*.*'))


def test_envoi_annonce_trop_gros_refuse_avant_reception(client, tmp_path):
    r = client.post('/api/commandes', content=b'--x--', headers={
        'content-type': 'multipart/form-data; boundary=x', 'content-length': str(TAILLE_MAX + 65 * 1024 + 1)})
    assert r.status_code == 413 and r.json()['raison'] == 'taille' and '26 Mo' in r.json()['message']
    assert not (tmp_path / 'donnees' / 'commandes').exists() or not any((tmp_path / 'donnees').rglob('*.*'))


def test_panne_de_base_apres_reception_ne_laisse_aucun_fichier(client, pdf, tmp_path, monkeypatch):
    from sqlalchemy.orm import Session

    def panne(self):
        raise OSError('base injoignable')
    monkeypatch.setattr(Session, 'commit', panne)
    with pytest.raises(OSError):
        envoyer(client, pdf)
    assert not any((tmp_path / 'donnees').rglob('*.*'))


def test_panne_avant_commit_ne_laisse_aucun_fichier(session_test, pdf, tmp_path, monkeypatch):
    import serveur.envois as envois

    def panne(*a, **k):
        raise OSError('base injoignable')
    monkeypatch.setattr(envois, 'ajouter_tache', panne)
    with pytest.raises(OSError):
        envois.enregistrer_envoi(session_test, tmp_path / 'd', 'x.pdf', io.BytesIO(pdf))
    assert not any((tmp_path / 'd').rglob('*.*'))


def test_envoi_sans_taille_annoncee_refuse(client, fabrique_test):
    def morceaux():  # envoi « chunked » : aucune taille annoncée, la barrière ne pourrait rien vérifier
        yield b'--x\r\nContent-Disposition: form-data; name="fichier"; filename="a.pdf"\r\n\r\n%PDF'
        yield b'0' * 1024 + b'\r\n--x--\r\n'
    r = client.post('/api/commandes', content=morceaux(), headers={'content-type': 'multipart/form-data; boundary=x'})
    assert r.status_code == 411 and 'taille' in r.json()['message']
    with fabrique_test() as s:
        assert s.scalar(select(func.count()).select_from(Commande)) == 0
