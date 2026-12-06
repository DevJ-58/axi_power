import io
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select

from serveur.api import creer_app
from serveur.informations import LOGO_MAX, MESSAGES_CHAMPS
from serveur.modeles import Commande, Fichier, StatutCommande
from tests.fabrique_docs import image_png

CODE = 'AXI-2345-6789-ABCD'
CHAMPS = {'whatsapp': '07 00 00 00 00', 'type_document': 'memoire', 'theme': 'Irriguer juste',
          'duree': '15', 'langue': 'fr', 'nom_etudiant': 'Awa Koné', 'ecole': 'INP-HB', 'encadreur': ''}


@pytest.fixture
def dossier(tmp_path):
    return tmp_path / 'donnees'


@pytest.fixture
def client(fabrique_test, dossier):
    return TestClient(creer_app(fabrique_test, dossier))


def fabriquer(fabrique, dossier, **valeurs):
    """Une commande comme après l'écran 1 : lue, avec pages et prix."""
    base = dict(code=CODE, statut=StatutCommande.creee, pages=34, prix=5000, nom_fichier='memoire.pdf',
                taille=1000, expiration=datetime.now(UTC) + timedelta(days=7))
    with fabrique() as s:
        s.add(Commande(**{**base, **valeurs}))
        s.commit()
    (dossier / 'commandes' / CODE).mkdir(parents=True, exist_ok=True)


@pytest.fixture
def commande_prete(fabrique_test, dossier):
    fabriquer(fabrique_test, dossier)


def envoyer(client, champs=CHAMPS, logo=None, retirer=False, code=CODE):
    files = {'logo': ('logo.png', io.BytesIO(logo), 'image/png')} if logo is not None else None
    data = {**champs, **({'retirer_logo': 'true'} if retirer else {})}
    return client.put(f'/api/commandes/{code}/informations', data=data, files=files)


def jpeg(w=200, h=100) -> bytes:
    tampon = io.BytesIO()
    Image.new('RGB', (w, h), (10, 120, 60)).save(tampon, 'JPEG')
    return tampon.getvalue()


def logos(dossier):
    return sorted(p.name for p in (dossier / 'commandes' / CODE).glob('logo*'))


def lignes_logo(fabrique):
    with fabrique() as s:
        return s.scalars(select(Fichier).where(Fichier.role == 'logo')).all()


def test_enregistrement_complet(client, commande_prete, fabrique_test):
    r = envoyer(client)
    assert r.status_code == 200 and r.json() == {'enregistre': True, 'logo': False}
    with fabrique_test() as s:
        c = s.scalar(select(Commande).where(Commande.code == CODE))
        assert (c.whatsapp, c.type_document, c.theme, c.duree, c.langue, c.nom_etudiant, c.ecole, c.encadreur) == \
            ('+2250700000000', 'memoire', 'Irriguer juste', 15, 'fr', 'Awa Koné', 'INP-HB', None)
        assert c.statut == StatutCommande.creee


def test_erreurs_champ_par_champ_et_rien_d_enregistre(client, commande_prete, fabrique_test):
    r = envoyer(client, {**CHAMPS, 'whatsapp': '0800', 'theme': 'ab'}, logo=image_png())
    assert r.status_code == 422
    assert r.json() == {'erreurs': {'whatsapp': MESSAGES_CHAMPS['whatsapp'], 'theme': MESSAGES_CHAMPS['theme']}}
    with fabrique_test() as s:
        assert s.scalar(select(Commande.whatsapp).where(Commande.code == CODE)) is None
    assert lignes_logo(fabrique_test) == []


def test_logo_png_et_jpeg_acceptes_rendus_en_png(client, commande_prete, fabrique_test, dossier):
    for octets in (image_png(), jpeg()):
        r = envoyer(client, logo=octets)
        assert r.status_code == 200 and r.json()['logo'] is True
        assert logos(dossier) == ['logo.png']
        with Image.open(dossier / 'commandes' / CODE / 'logo.png') as im:
            assert im.format == 'PNG'
    (ligne,) = lignes_logo(fabrique_test)
    with fabrique_test() as s:
        expiration = s.scalar(select(Commande.expiration).where(Commande.code == CODE))
    assert ligne.supprimer_le == expiration and ligne.chemin.endswith('logo.png')


def test_faux_png_refuse(client, commande_prete, fabrique_test, dossier):
    r = envoyer(client, logo=b'\x89PNG\r\n\x1a\n' + b'pas une image' * 20)
    assert r.status_code == 422 and r.json() == {'erreurs': {'logo': MESSAGES_CHAMPS['logo']}}
    assert logos(dossier) == [] and lignes_logo(fabrique_test) == []


def test_logo_trop_gros_ou_trop_de_pixels(client, commande_prete, dossier):
    r = envoyer(client, logo=image_png() + b'0' * LOGO_MAX)
    assert r.status_code == 422 and 'logo' in r.json()['erreurs']
    tampon = io.BytesIO()
    Image.new('1', (6000, 6000)).save(tampon, 'PNG')  # 36 millions de pixels, quelques Ko
    r = envoyer(client, logo=tampon.getvalue())
    assert r.status_code == 422 and 'logo' in r.json()['erreurs']
    assert logos(dossier) == []


def test_logo_remplace_puis_retire(client, commande_prete, fabrique_test, dossier):
    envoyer(client, logo=image_png())
    envoyer(client, logo=jpeg())
    assert logos(dossier) == ['logo.png'] and len(lignes_logo(fabrique_test)) == 1
    r = envoyer(client)  # sans logo ni retrait : le logo reste
    assert r.json()['logo'] is True and logos(dossier) == ['logo.png']
    r = envoyer(client, retirer=True)
    assert r.status_code == 200 and r.json()['logo'] is False
    assert logos(dossier) == [] and lignes_logo(fabrique_test) == []


def test_panne_de_base_ne_laisse_pas_de_logo(client, commande_prete, dossier, monkeypatch):
    from sqlalchemy.orm import Session

    def panne(self):
        raise OSError('base injoignable')
    monkeypatch.setattr(Session, 'commit', panne)
    with pytest.raises(OSError):
        envoyer(client, logo=image_png())
    assert logos(dossier) == []


def test_panne_de_base_garde_l_ancien_logo(client, commande_prete, fabrique_test, dossier, monkeypatch):
    envoyer(client, logo=image_png())
    from sqlalchemy.orm import Session

    def panne(self):
        raise OSError('base injoignable')
    monkeypatch.setattr(Session, 'commit', panne)
    with pytest.raises(OSError):
        envoyer(client, logo=jpeg())
    monkeypatch.undo()
    (ligne,) = lignes_logo(fabrique_test)
    assert logos(dossier) == ['logo.png'] and (dossier / 'commandes' / CODE / 'logo.png').exists()


@pytest.mark.parametrize('valeurs, message', [
    ({'refus': 'scanne', 'pages': None, 'prix': None}, "Ton document n'est pas encore prêt. Reviens à l'étape 1."),
    ({'pages': None, 'prix': None}, "Ton document n'est pas encore prêt. Reviens à l'étape 1."),
    ({'statut': StatutCommande.en_analyse}, 'Ton analyse a commencé : tes informations ne peuvent plus changer.'),
    ({'expiration': datetime.now(UTC) - timedelta(minutes=1)},
     'Cette commande a expiré. Recommence en envoyant ton document.'),
])
def test_commande_fermee(client, fabrique_test, dossier, valeurs, message):
    fabriquer(fabrique_test, dossier, **valeurs)
    r = envoyer(client, logo=image_png())
    assert r.status_code == 409 and r.json() == {'message': message}
    assert logos(dossier) == []


def test_code_inconnu(client):
    r = envoyer(client, code='AXI-ZZZZ-ZZZZ-ZZZZ')
    assert r.status_code == 404 and r.json() == {'message': 'Commande introuvable.'}


def test_envoi_annonce_trop_gros(client, commande_prete):
    r = client.put(f'/api/commandes/{CODE}/informations', content=b'--x--', headers={
        'content-type': 'multipart/form-data; boundary=x', 'content-length': str(300 * 1024 * 1024)})
    assert r.status_code == 413 and r.json() == {'erreurs': {'logo': MESSAGES_CHAMPS['logo']}}
