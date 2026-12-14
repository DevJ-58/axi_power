"""Fabrication de l'aperçu (tâche « generer »), autre version, modifier, réessayer (données fictives).

Le générateur et LibreOffice sont remplacés par des doubles : ils ont leurs propres tests.
"""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from generateur.construire import TexteTropLongPlan
from serveur import apercu
from serveur.api import creer_app
from serveur.modeles import Commande, EtatTache, Fichier, StatutCommande, Tache
from serveur.plan import PlanRefuse
from tests.test_plan_api import CODE, faire, url  # noqa: F401  (fixture réutilisée)

N_IMAGES = 3


@pytest.fixture
def client(fabrique_test, tmp_path):
    return TestClient(creer_app(fabrique_test, tmp_path / 'donnees'))


@pytest.fixture
def doubles(monkeypatch):
    """construire écrit un faux .pptx ; pptx_en_images écrit N_IMAGES faux JPEG. erreur : à lever."""
    etat = {'erreur': None, 'versions': []}

    def construire(chemin_json, sortie, version=0):
        etat['versions'].append(version)
        etat['finale'] = json.loads(Path(chemin_json).read_text(encoding='utf-8'))
        if etat['erreur']:
            raise etat['erreur']
        Path(sortie).write_bytes(b'pptx')
        return {'ok': True, 'n': N_IMAGES, 'texte': ''}

    def images(pptx, dossier, avancer=None):
        dossier = Path(dossier)
        dossier.mkdir(parents=True, exist_ok=True)
        sorties = []
        for i in range(1, N_IMAGES + 1):
            (dossier / f'{i}.jpg').write_bytes(b'jpg')
            sorties.append(dossier / f'{i}.jpg')
            if avancer:
                avancer(i, N_IMAGES)
        return sorties

    monkeypatch.setattr(apercu, 'construire', construire)
    monkeypatch.setattr(apercu, 'pptx_en_images', images)
    return etat


def valider(client):
    v = client.get(url()).json()['version']
    return client.post(url('/valider'), json={'version': v})


def taches(fabrique_test, etat=None):
    with fabrique_test() as s:
        q = select(Tache).where(Tache.type == 'generer')
        if etat:
            q = q.where(Tache.etat == etat)
        return s.scalars(q.order_by(Tache.id)).all()


def executer(fabrique_test):
    """Exécute la tâche generer en attente, comme le travailleur."""
    from serveur.travailleur import executer_une
    with fabrique_test() as s:
        for t in s.scalars(select(Tache).where(Tache.etat == EtatTache.attente)).all():
            t.executer_apres = t.cree_le  # prête tout de suite
        s.commit()
        executer_une(s)


def commande(fabrique_test):
    with fabrique_test() as s:
        return s.scalar(select(Commande).where(Commande.code == CODE))


def image_1(fabrique_test):
    with fabrique_test() as s:  # session fermée : une session ouverte bloquerait le vidage des tables
        return apercu.chemin_image(s, CODE, 1)


def plan_json(dossier):
    return json.loads((dossier / 'plan.json').read_text(encoding='utf-8'))


def lire(client):
    return client.get(f'/api/commandes/{CODE}/apercu').json()


def test_valider_met_une_tache_en_file(client, faire, fabrique_test):
    dossier = faire()
    assert valider(client).status_code == 200
    t = taches(fabrique_test)
    assert len(t) == 1 and t[0].donnees == {'plan': plan_json(dossier)['version']}
    assert lire(client)['etat'] == 'en_cours'


def test_double_valider_une_seule_tache(client, faire, fabrique_test):
    faire()
    v = client.get(url()).json()['version']
    client.post(url('/valider'), json={'version': v})
    client.post(url('/valider'), json={'version': v})
    assert len(taches(fabrique_test)) == 1


def test_generer_reussi(client, faire, fabrique_test, doubles):
    faire()
    valider(client)
    executer(fabrique_test)
    assert commande(fabrique_test).statut == StatutCommande.apercu_pret
    e = lire(client)
    assert e['etat'] == 'pret' and [i['n'] for i in e['images']] == [1, 2, 3]
    assert e['regenerations'] == 0 and e['regenerations_max'] == 2 and doubles['versions'] == [0]
    assert [d['id'] for d in doubles['finale']['parties'][0]['diapos']][0] == 'd1'
    with fabrique_test() as s:
        roles = [f.role for f in s.scalars(select(Fichier).where(Fichier.supprime_le.is_(None))).all()]
    assert roles.count('pptx') == 1 and roles.count('apercu') == N_IMAGES


def test_progression_lisible_pendant_la_fabrication(client, faire, fabrique_test, monkeypatch, doubles):
    faire()
    valider(client)
    vu = []
    original = apercu.pptx_en_images

    def images(pptx, dossier, avancer=None):
        def suivre(fait, total):
            avancer(fait, total)
            vu.append(lire(client))
        return original(pptx, dossier, suivre)
    monkeypatch.setattr(apercu, 'pptx_en_images', images)
    executer(fabrique_test)
    assert vu[0]['etat'] == 'en_cours' and (vu[0]['fait'], vu[0]['total']) == (1, N_IMAGES)
    assert [x['statut'] for x in vu[0]['etapes']] == ['fait', 'fait', 'cours']


def test_trop_long_rouvre_le_plan(client, faire, fabrique_test, doubles):
    dossier = faire()
    valider(client)
    doubles['erreur'] = TexteTropLongPlan('d2', 'diapo 7 (tableau) : trop long')
    executer(fabrique_test)
    p = plan_json(dossier)
    d2 = next(d for d in p['parties'][0]['diapos'] if d['id'] == 'd2')
    assert p['valide'] is False and d2['bloquee']['raison'] == 'trop_long'
    assert commande(fabrique_test).statut == StatutCommande.plan_pret
    e = lire(client)
    assert e['etat'] == 'trop_long' and e['diapo'] == 'd2'
    assert e['message'] == 'Ce texte est trop long pour tenir sur la diapo : raccourcis-le.'


def test_trop_long_sur_une_partie(client, faire, fabrique_test, doubles):
    dossier = faire()
    valider(client)
    doubles['erreur'] = TexteTropLongPlan('partie:1', 'intercalaire trop long')  # 2e partie, comptée depuis 0
    executer(fabrique_test)
    assert plan_json(dossier)['parties'][1]['bloquee']['raison'] == 'trop_long'
    assert lire(client)['diapo'] == 'partie:2'  # l'écran Plan compte depuis 1


def test_couverture_trop_longue_echec(client, faire, fabrique_test, doubles):
    faire()
    valider(client)
    doubles['erreur'] = TexteTropLongPlan('couverture', 'couverture trop longue')
    executer(fabrique_test)
    e = lire(client)
    assert e['etat'] == 'echec'
    assert e['message'] == 'Ton thème est trop long pour la couverture : écris-nous sur WhatsApp.'


def test_plan_change_pendant_la_fabrication(client, faire, fabrique_test, doubles):
    dossier = faire()
    valider(client)
    with fabrique_test() as s:  # la tâche porte une ancienne version du plan
        t = s.scalar(select(Tache).where(Tache.type == 'generer'))
        t.donnees = {'plan': t.donnees['plan'] - 1}
        s.commit()
    executer(fabrique_test)
    assert doubles['versions'] == [] and commande(fabrique_test).statut == StatutCommande.plan_pret
    assert plan_json(dossier)['valide'] is True


def test_rouvrir_et_modifier_refuses_pendant_la_fabrication(client, faire):
    faire()
    valider(client)
    for r in (client.post(url('/rouvrir')), client.post(f'/api/commandes/{CODE}/apercu/modifier')):
        assert r.status_code == 409 and r.json()['message'] == 'Ton aperçu est en cours de fabrication.'
    assert client.get(url()).status_code == 200  # lire reste possible


def test_autre_version(client, faire, fabrique_test, doubles):
    faire()
    valider(client)
    executer(fabrique_test)
    for n in (1, 2):
        r = client.post(f'/api/commandes/{CODE}/apercu/autre-version')
        assert r.status_code == 200 and r.json()['etat'] == 'en_cours'
        executer(fabrique_test)
        assert lire(client)['regenerations'] == n
    assert doubles['versions'] == [0, 1, 2]
    urls = [i['url'] for i in lire(client)['images']]
    assert len(set(urls)) == N_IMAGES and all('?v=' in u for u in urls)
    r = client.post(f'/api/commandes/{CODE}/apercu/autre-version')
    assert r.status_code == 409 and r.json()['message'] == 'Tu as utilisé tes 2 autres versions.'


def test_anciennes_images_gardees_jusqu_a_la_nouvelle(client, faire, fabrique_test, doubles):
    faire()
    valider(client)
    executer(fabrique_test)
    url_avant = lire(client)['images'][0]['url']
    avant = image_1(fabrique_test)
    client.post(f'/api/commandes/{CODE}/apercu/autre-version')
    assert avant.is_file()  # pas encore remplacée
    executer(fabrique_test)
    apres = image_1(fabrique_test)
    assert apres != avant and apres.is_file() and not avant.exists()
    url_apres = lire(client)['images'][0]['url']
    assert url_apres != url_avant  # le navigateur ne garde pas l'ancienne image en cache
    assert client.get(url_apres).status_code == 200
    with fabrique_test() as s:
        vivants = s.scalars(select(Fichier).where(Fichier.role == 'apercu', Fichier.supprime_le.is_(None))).all()
    assert len(vivants) == N_IMAGES


def test_modifier_efface_et_rouvre(client, faire, fabrique_test, doubles):
    dossier = faire()
    valider(client)
    executer(fabrique_test)
    image = image_1(fabrique_test)
    r = client.post(f'/api/commandes/{CODE}/apercu/modifier')
    assert r.status_code == 200
    c = commande(fabrique_test)
    assert c.statut == StatutCommande.plan_pret and c.regenerations == 0
    assert plan_json(dossier)['valide'] is False and not image.exists()
    with fabrique_test() as s:
        assert not s.scalars(select(Fichier).where(Fichier.role.in_(('pptx', 'apercu')),
                                                   Fichier.supprime_le.is_(None))).all()
    valider(client)  # revalider ne compte pas une autre version
    executer(fabrique_test)
    assert lire(client)['regenerations'] == 0 and doubles['versions'] == [0, 0]


def test_echec_technique_puis_reessayer(client, faire, fabrique_test, doubles):
    from generateur.rendu import RenduImpossible
    from serveur.file_taches import ESSAIS_MAX
    faire()
    valider(client)
    doubles['erreur'] = RenduImpossible('délai dépassé')
    for _ in range(ESSAIS_MAX):
        executer(fabrique_test)
    e = lire(client)
    assert e['etat'] == 'echec' and e['message'] == 'La fabrication a échoué.'
    doubles['erreur'] = None
    assert client.post(f'/api/commandes/{CODE}/apercu/reessayer').status_code == 200
    executer(fabrique_test)
    assert lire(client)['etat'] == 'pret' and commande(fabrique_test).regenerations == 0


def test_reessayer_refuse_si_pas_en_echec(client, faire, fabrique_test, doubles):
    faire()
    valider(client)
    executer(fabrique_test)
    assert client.post(f'/api/commandes/{CODE}/apercu/reessayer').status_code == 409


def test_suivi_plan_valide_mene_a_l_apercu(client, faire, fabrique_test):
    faire()
    valider(client)
    r = client.post('/api/suivi', json={'code': CODE, 'whatsapp': '0700000000'})
    assert r.json()['ecran'] == 'apercu'


def test_suivi_plan_ouvert_mene_au_plan(client, faire):
    faire()
    r = client.post('/api/suivi', json={'code': CODE, 'whatsapp': '0700000000'})
    assert r.json()['ecran'] == 'plan'


# ───────────── relecture finale ─────────────

def test_commande_verrouillee_un_instant_la_tache_attend(client, faire, fabrique_test, doubles):
    """Un autre accès tient la commande quand la tâche démarre : elle attend au lieu d'abandonner sans rien dire."""
    import threading
    import time
    faire()
    valider(client)
    tenue = fabrique_test()
    tenue.scalar(select(Commande).where(Commande.code == CODE).with_for_update())

    def travailler():
        with fabrique_test() as s:
            tache = s.scalar(select(Tache).where(Tache.type == 'generer'))
            apercu.generer(s, tache)
            tache.etat = EtatTache.faite  # comme le travailleur
            s.commit()
    t = threading.Thread(target=travailler)
    t.start()
    time.sleep(5)  # ouvrir une connexion prend jusqu à 2 s ici : la tâche démarre bien avant
    tenue.commit()
    tenue.close()
    t.join(30)
    assert lire(client)['etat'] == 'pret'


def test_autre_version_ratee_se_voit_et_se_reessaie(client, faire, fabrique_test, doubles):
    from generateur.rendu import RenduImpossible
    from serveur.file_taches import ESSAIS_MAX
    faire()
    valider(client)
    executer(fabrique_test)
    client.post(f'/api/commandes/{CODE}/apercu/autre-version')
    doubles['erreur'] = RenduImpossible('délai dépassé')
    for _ in range(ESSAIS_MAX):
        executer(fabrique_test)
    e = lire(client)
    assert e['etat'] == 'echec' and e['message'] == 'La fabrication a échoué.'
    doubles['erreur'] = None
    assert client.post(f'/api/commandes/{CODE}/apercu/reessayer').status_code == 200
    executer(fabrique_test)
    e = lire(client)
    assert e['etat'] == 'pret' and e['regenerations'] == 1  # réessayer ne compte pas une version de plus


def test_echec_technique_ne_laisse_aucun_fichier(client, faire, fabrique_test, doubles):
    from generateur.rendu import RenduImpossible
    from serveur.file_taches import ESSAIS_MAX
    dossier = faire()
    valider(client)
    doubles['erreur'] = RenduImpossible('délai dépassé')
    for _ in range(ESSAIS_MAX):
        executer(fabrique_test)
    assert not [p for p in (dossier / 'apercu').rglob('*') if p.is_file()]


def test_verrou_relache_pendant_la_conversion(client, faire, fabrique_test, monkeypatch, doubles):
    """Pendant LibreOffice, la commande n'est pas verrouillée : l'écran Plan répond tout de suite."""
    faire()
    valider(client)
    vu = []
    original = apercu.pptx_en_images

    def images(pptx, dossier, avancer=None):
        with fabrique_test() as s:  # NOWAIT : échoue si la commande est verrouillée
            vu.append(s.scalar(select(Commande.id).where(Commande.code == CODE).with_for_update(nowait=True)))
            s.rollback()
        return original(pptx, dossier, avancer)
    monkeypatch.setattr(apercu, 'pptx_en_images', images)
    executer(fabrique_test)
    assert vu and vu[0] is not None and lire(client)['etat'] == 'pret'


def test_polices_absentes_notees_au_journal(client, faire, fabrique_test, monkeypatch, doubles):
    from serveur.modeles import Journal
    monkeypatch.setattr(apercu, 'polices_trouvees', lambda titres, texte: {titres: False, texte: True})
    faire()
    valider(client)
    executer(fabrique_test)
    with fabrique_test() as s:
        j = s.scalars(select(Journal).where(Journal.action == 'polices_absentes')).all()
    assert len(j) == 1 and j[0].detail['polices'] == ['Syne']
