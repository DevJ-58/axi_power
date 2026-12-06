from moteur.anonymisation import anonymiser, reinjecter

# Valeurs fictives (aucune donnée réelle d'étudiant).
CONNUS = {'etudiant': 'Awa Koné', 'ecole': 'INP-HB', 'encadreur': 'Dr Yao', 'telephone': '+2250700000000'}


def test_valeurs_connues_retirees():
    texte = 'Mémoire de Awa Koné, INP-HB, encadré par Dr Yao.'
    assert anonymiser(texte, CONNUS) == 'Mémoire de [ÉTUDIANT], [ÉCOLE], encadré par [ENCADREUR].'


def test_casse_et_accents():
    assert anonymiser('Rédigé par AWA KONE.', CONNUS) == 'Rédigé par [ÉTUDIANT].'
    assert anonymiser('rédigé par awa koné', CONNUS) == 'rédigé par [ÉTUDIANT]'
    assert anonymiser("École : inp-hb", CONNUS) == 'École : [ÉCOLE]'


def test_prenom_ou_nom_seul():
    assert anonymiser('Koné a mesuré le débit.', CONNUS) == '[ÉTUDIANT] a mesuré le débit.'
    assert anonymiser('Merci à Awa.', CONNUS) == 'Merci à [ÉTUDIANT].'
    assert anonymiser("Selon Yao, l'eau manque.", CONNUS) == "Selon [ENCADREUR], l'eau manque."


def test_mots_courts_et_mots_entiers():
    connus = {'etudiant': 'Al Bé', 'ecole': None, 'encadreur': None, 'telephone': None}
    assert anonymiser('Albert et Bébé, Al et Bé.', connus) == 'Albert et Bébé, Al et Bé.'
    assert anonymiser('Al Bé a écrit.', connus) == '[ÉTUDIANT] a écrit.'  # le nom complet, lui, est retiré
    assert anonymiser('La famille Konéba.', CONNUS) == 'La famille Konéba.'


def test_emails_et_telephones():
    texte = ('Écrire à a.b@x.ci ou au +225 07 00 00 00 00, au 07 00 00 00 00, au 0700000000 '
             'ou au 05.11.22.33.44. En 2024, 34 pages et 1 250 000 FCFA.')
    attendu = ('Écrire à [E-MAIL] ou au [TÉLÉPHONE], au [TÉLÉPHONE], au [TÉLÉPHONE] '
               'ou au [TÉLÉPHONE]. En 2024, 34 pages et 1 250 000 FCFA.')
    assert anonymiser(texte, CONNUS) == attendu


def test_reinjecter():
    valeur = {'titre': 'Soutenance de [ÉTUDIANT]', 'meta': {'ecole': '[ÉCOLE]', 'contact': '[E-MAIL]'},
              'puces': ['[ENCADREUR] a validé', '[TÉLÉPHONE]'], 'pages': 34, 'ok': True, 'rien': None}
    assert reinjecter(valeur, CONNUS) == {
        'titre': 'Soutenance de Awa Koné', 'meta': {'ecole': 'INP-HB', 'contact': '[E-MAIL]'},
        'puces': ['Dr Yao a validé', '[TÉLÉPHONE]'], 'pages': 34, 'ok': True, 'rien': None}


def test_connus_vides():
    connus = {'etudiant': None, 'ecole': '', 'encadreur': '  ', 'telephone': None}
    assert anonymiser('Texte sans rien de connu.', connus) == 'Texte sans rien de connu.'
    assert reinjecter('[ÉCOLE]', connus) == '[ÉCOLE]'
