"""Les routes de l'écran Plan : lire, modifier, supprimer, réordonner, valider (données fictives)."""
import copy
import json
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from serveur.api import creer_app
from serveur.modeles import Commande, Fichier, StatutCommande
from tests.test_edition import analyse, document, soutenance

CODE = 'AXI-TEST-PLAN-0001'


@pytest.fixture
def client(fabrique_test, tmp_path):
    return TestClient(creer_app(fabrique_test, tmp_path / 'donnees'))


@pytest.fixture
def faire(fabrique_test, tmp_path):
    def faire(code=CODE, statut=StatutCommande.plan_pret, bloquer=False):
        dossier = tmp_path / code
        (dossier / 'images').mkdir(parents=True)
        Image.new('RGB', (40, 30), 'white').save(dossier / 'images' / 'img1.png')
        s = soutenance(str(dossier / 'images'))
        if bloquer:
            s['parties'][0]['diapos'][1]['bloquee'] = {'raison': 'chiffre_inconnu', 'nombres': ['99']}
        fichiers = {'extrait': document().vers_dict(), 'analyse': analyse(), 'soutenance': s}
        with fabrique_test() as session:
            c = Commande(code=code, statut=statut, expiration=datetime.now(UTC) + timedelta(days=7), pages=4,
                         prix=3000, nb_diapos=10, whatsapp='+2250700000000')
            session.add(c)
            session.flush()
            for role, contenu in fichiers.items():
                chemin = dossier / f'{role}.json'
                chemin.write_text(json.dumps(contenu, ensure_ascii=False), encoding='utf-8')
                session.add(Fichier(commande_id=c.id, role=role, chemin=str(chemin),
                                    supprimer_le=datetime.now(UTC) + timedelta(days=7)))
            session.commit()
        return dossier
    return faire


def url(suite='', code=CODE):
    return f'/api/commandes/{code}/plan{suite}'


def diapo(plan, ident):
    return next(d for p in plan['parties'] for d in p['diapos'] if d['id'] == ident)


def test_lire_cree_le_plan_sans_chemin(client, faire):
    dossier = faire()
    avant = (dossier / 'soutenance.json').read_text(encoding='utf-8')
    r = client.get(url())
    assert r.status_code == 200
    p = r.json()
    assert p['version'] == 1 and p['valide'] is False and diapo(p, 'd1')['source'] == 'p. 1'
    assert p['parties'][1]['images'] == [{'nom': 'img1.png', 'page': 3, 'legende': 'Photo de la parcelle'}]
    assert any(a['type'] == 'manquante' for a in p['alertes']) and p['nb_diapos'] == 6
    texte = json.dumps(p)
    assert str(dossier).replace('\\', '\\\\') not in texte and ':\\\\' not in texte and 'donnees' not in texte
    assert (dossier / 'soutenance.json').read_text(encoding='utf-8') == avant
    assert (dossier / 'plan.json').exists()


def test_pas_pret_409_et_introuvable_404(client, faire):
    faire(statut=StatutCommande.en_analyse)
    assert client.get(url()).status_code == 409
    assert client.get(url(code='AXI-NONE-NONE-NONE')).status_code == 404


def test_enregistrer_diapo_et_version(client, faire):
    faire()
    d = diapo(client.get(url()).json(), 'd1')
    d['puces'][0]['texte'] = 'Près de 40 % perdus'
    r = client.put(url('/diapos/d1'), json={'version': 1, 'diapo': d})
    assert r.status_code == 200 and r.json()['version'] == 2
    assert diapo(r.json(), 'd1')['puces'][0]['texte'] == 'Près de 40 % perdus'
    r = client.put(url('/diapos/d1'), json={'version': 1, 'diapo': d})
    assert r.status_code == 409 and 'Recharge' in r.json()['message']
    assert client.put(url('/diapos/d99'), json={'version': 2, 'diapo': d}).status_code == 404


def test_enregistrer_chiffre_invente_422(client, faire):
    faire()
    d = diapo(client.get(url()).json(), 'd1')
    d['notes'] = 'On gagne 73 % de temps.'
    r = client.put(url('/diapos/d1'), json={'version': 1, 'diapo': d})
    assert r.status_code == 422 and '73' in r.json()['erreurs']['chiffres']
    assert client.get(url()).json()['version'] == 1


def test_supprimer_et_derniere_diapo(client, faire):
    faire()
    client.get(url())
    r = client.delete(url('/diapos/d1?version=1'))
    assert r.status_code == 200 and r.json()['nb_diapos'] == 5
    assert client.delete(url('/diapos/d2?version=2')).status_code == 200
    r = client.delete(url('/diapos/d3?version=3'))
    assert r.status_code == 409 and 'au moins une diapo' in r.json()['message']


def test_ordre_meme_ensemble_seulement(client, faire):
    faire()
    client.get(url())
    r = client.put(url('/ordre'), json={'version': 1, 'parties': [['d3', 'd1', 'd2'], ['d4', 'd5', 'd6']]})
    assert r.status_code == 200 and [d['id'] for d in r.json()['parties'][0]['diapos']] == ['d3', 'd1', 'd2']
    for mauvais in ([['d1', 'd2'], ['d4', 'd5', 'd6']], [['d1', 'd2', 'd4'], ['d3', 'd5', 'd6']]):
        assert client.put(url('/ordre'), json={'version': 2, 'parties': mauvais}).status_code == 422


def test_bloquee_empeche_valider_puis_correction(client, faire, fabrique_test):
    faire(bloquer=True)
    p = client.get(url()).json()
    assert any(a['type'] == 'chiffre_inconnu' and a['diapo'] == 'd2' for a in p['alertes'])
    r = client.post(url('/valider'), json={'version': 1})
    assert r.status_code == 409 and 'rouge' in r.json()['message']
    d = diapo(p, 'd2')
    assert client.put(url('/diapos/d2'), json={'version': 1, 'diapo': d}).json().get('version') == 2
    assert 'bloquee' not in diapo(client.get(url()).json(), 'd2')
    assert client.post(url('/valider'), json={'version': 2}).json()['valide'] is True
    r = client.put(url('/diapos/d2'), json={'version': 3, 'diapo': d})
    assert r.status_code == 409 and r.json()['message'] == 'Ton aperçu est en cours de fabrication.'
    from sqlalchemy import update
    from serveur.modeles import EtatTache, Tache
    with fabrique_test() as s:  # la fabrication de l'aperçu est finie
        s.execute(update(Tache).where(Tache.type == 'generer').values(etat=EtatTache.faite))
        s.commit()
    r = client.put(url('/diapos/d2'), json={'version': 3, 'diapo': d})
    assert r.status_code == 409 and 'Rouvre' in r.json()['message']
    assert client.post(url('/rouvrir')).json()['valide'] is False
    assert client.put(url('/diapos/d2'), json={'version': 4, 'diapo': d}).status_code == 200


def test_parties_conclusion_notes(client, faire):
    faire()
    client.get(url())
    r = client.put(url('/parties/1'), json={'version': 1, 'titre': 'Le terrain', 'accroche': 'Où tout commence'})
    assert r.status_code == 200 and r.json()['parties'][0]['titre'] == 'Le terrain'
    assert client.put(url('/parties/9'), json={'version': 2, 'titre': 'X', 'accroche': ''}).status_code == 404
    r = client.put(url('/conclusion'), json={'version': 2, 'conclusion': {'phrase': 'Gain de 66 %.', 'bilan': [],
                                                                          'perspectives': []}})
    assert r.status_code == 422
    r = client.put(url('/notes-fixes'), json={'version': 2, 'notes_fixes': {'couverture': 'Bonjour à tous.',
                                                                          'sommaire': '', 'intercalaires': ['', '']}})
    assert r.status_code == 200 and r.json()['notes_fixes']['couverture'] == 'Bonjour à tous.'


def test_revenir_a_la_proposition(client, faire):
    faire()
    client.get(url())
    client.delete(url('/diapos/d1?version=1'))
    r = client.post(url('/revenir'), json={'version': 2})
    assert r.status_code == 200 and r.json()['version'] == 3 and r.json()['nb_diapos'] == 6


def test_images_permises_et_protegees(client, faire):
    faire()
    client.get(url())
    r = client.get(f'/api/commandes/{CODE}/images/img1.png')
    assert r.status_code == 200 and r.headers['content-type'] == 'image/png'
    for nom in ('..%2Fextrait.json', 'inconnue.png', '..', 'extrait.json'):
        assert client.get(f'/api/commandes/{CODE}/images/{nom}').status_code == 404
    d = diapo(client.get(url()).json(), 'd5')
    d['image'] = 'img0.png'
    assert client.put(url('/diapos/d5'), json={'version': 1, 'diapo': d}).status_code == 422


def test_corps_illisible_422(client, faire):
    faire()
    client.get(url())
    assert client.put(url('/diapos/d1'), content=b'{', headers={'Content-Type': 'application/json'}).status_code == 422
    assert client.put(url('/diapos/d1'), json={'version': 'x', 'diapo': []}).status_code == 422


def test_formes(client):
    r = client.get('/api/formes').json()
    assert 'points_cles' in r['formes'] and r['limites']['titre'] == 70 and r['communs'][0]['cle'] == 'titre'


def _marquer(dossier, ou):
    """Comme la fabrication de l'aperçu : un élément trop long, plan rouvert."""
    plan = json.loads((dossier / 'plan.json').read_text(encoding='utf-8'))
    marque = {'raison': 'trop_long', 'message': 'Ce texte est trop long pour tenir sur la diapo : raccourcis-le.'}
    if ou == 'conclusion':
        plan['conclusion'] = {'phrase': 'Gain de 66 %.', 'bloquee': marque}
    else:
        plan['parties'][0]['bloquee'] = marque
    (dossier / 'plan.json').write_text(json.dumps(plan, ensure_ascii=False), encoding='utf-8')
    return plan['version']


@pytest.mark.parametrize('ou,ident', [('partie', 'partie:1'), ('conclusion', 'conclusion')])
def test_element_trop_long_signale_et_bloque(client, faire, ou, ident):
    dossier = faire()
    client.get(url())
    v = _marquer(dossier, ou)
    p = client.get(url()).json()
    assert {'type': 'trop_long', 'diapo': ident,
            'message': 'Ce texte est trop long pour tenir sur la diapo : raccourcis-le.'} in p['alertes']
    bloquee = p['parties'][0].get('bloquee') if ou == 'partie' else p['conclusion'].get('bloquee')
    assert bloquee['raison'] == 'trop_long'
    r = client.post(url('/valider'), json={'version': v})
    assert r.status_code == 409 and 'rouge' in r.json()['message']


def test_partie_reecrite_debloquee(client, faire):
    dossier = faire()
    p = client.get(url()).json()
    v = _marquer(dossier, 'partie')
    r = client.put(url('/parties/1'), json={'version': v, 'titre': p['parties'][0]['titre'], 'accroche': ''})
    assert r.status_code == 200 and 'bloquee' not in r.json()['parties'][0]
    assert not [a for a in r.json()['alertes'] if a['type'] == 'trop_long']
