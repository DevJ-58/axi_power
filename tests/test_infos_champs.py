from datetime import UTC, datetime, timedelta

import pytest

from serveur.informations import MESSAGES_CHAMPS, verifier_informations
from serveur.modeles import Commande, StatutCommande

BON = {'whatsapp': '07 00 00 00 00', 'type_document': 'memoire', 'theme': 'Irriguer juste',
       'duree': '15', 'langue': 'fr', 'nom_etudiant': 'Awa Koné', 'ecole': 'INP-HB', 'encadreur': ''}


def avec(**changes):
    return {**BON, **changes}


def test_formulaire_complet():
    propres, erreurs = verifier_informations(BON)
    assert erreurs == {}
    assert propres == {'whatsapp': '+2250700000000', 'type_document': 'memoire', 'theme': 'Irriguer juste',
                       'duree': 15, 'langue': 'fr', 'nom_etudiant': 'Awa Koné', 'ecole': 'INP-HB',
                       'encadreur': None}


@pytest.mark.parametrize('saisie', ['0700000000', '07.00.00.00.00', '07-00-00-00-00',
                                    '+225 07 00 00 00 00', '2250700000000', '0123456789', '0598765432'])
def test_numero_formes_acceptees(saisie):
    propres, erreurs = verifier_informations(avec(whatsapp=saisie))
    assert erreurs == {} and propres['whatsapp'].startswith('+225') and len(propres['whatsapp']) == 14


@pytest.mark.parametrize('saisie', ['070000000', '2700000000', '0800000000', '07000000000', 'abc', '', None,
                                    '+33 6 12 34 56 78'])
def test_numero_refuse(saisie):
    _, erreurs = verifier_informations(avec(whatsapp=saisie))
    assert erreurs == {'whatsapp': MESSAGES_CHAMPS['whatsapp']}


def test_regles_des_textes():
    assert 'theme' in verifier_informations(avec(theme='ab'))[1]
    assert verifier_informations(avec(theme='x' * 90))[1] == {}
    assert 'theme' in verifier_informations(avec(theme='x' * 91))[1]
    assert 'nom_etudiant' in verifier_informations(avec(nom_etudiant='  '))[1]
    assert 'ecole' in verifier_informations(avec(ecole='A'))[1]
    assert 'encadreur' in verifier_informations(avec(encadreur='x' * 81))[1]
    assert verifier_informations(avec(encadreur=' Dr Yao '))[0]['encadreur'] == 'Dr Yao'
    _, erreurs = verifier_informations(avec(theme=None, nom_etudiant=None, ecole=None))
    assert erreurs == {k: MESSAGES_CHAMPS[k] for k in ('theme', 'nom_etudiant', 'ecole')}


def test_choix_fermes():
    _, erreurs = verifier_informations(avec(type_document='these', duree='25', langue='de'))
    assert set(erreurs) == {'type_document', 'duree', 'langue'}
    for type_doc in ('memoire', 'rapport_stage', 'expose', 'projet'):
        assert verifier_informations(avec(type_document=type_doc))[1] == {}
    for duree in ('10', '15', '20', '30'):
        assert verifier_informations(avec(duree=duree))[0]['duree'] == int(duree)


def test_caracteres_de_controle_retires():
    assert verifier_informations(avec(theme='Irriguer\x00 juste\n'))[0]['theme'] == 'Irriguer juste'


def test_colonnes_en_base(session_test):
    c = Commande(code='AXI-TEST-0000-0001', statut=StatutCommande.creee, theme='Irriguer juste', duree=15,
                 nom_etudiant='Awa Koné', ecole='INP-HB', encadreur=None,
                 expiration=datetime.now(UTC) + timedelta(days=7))
    session_test.add(c)
    session_test.flush()
    session_test.expire_all()
    relue = session_test.get(Commande, c.id)
    assert (relue.theme, relue.duree, relue.nom_etudiant, relue.ecole, relue.encadreur) == \
        ('Irriguer juste', 15, 'Awa Koné', 'INP-HB', None)
