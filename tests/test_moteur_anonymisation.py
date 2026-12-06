import json

from extraction.modele import Bloc, DocumentExtrait
from moteur.anonymisation import anonymiser, anonymiser_document, connus_de, reinjecter

# Valeurs fictives (aucune donnée réelle d'étudiant).
CONNUS = {'etudiant': 'Awa Koné', 'ecole': 'INP-HB', 'encadreur': 'Dr Yao', 'telephone': '+2250700000000'}


def anon(texte, connus=CONNUS):
    return anonymiser(texte, connus)[0]


def test_valeurs_connues_retirees():
    texte = 'Mémoire de Awa Koné, INP-HB, encadré par Dr Yao.'
    assert anon(texte) == 'Mémoire de [ÉTUDIANT-1], [ÉCOLE-1], encadré par [ENCADREUR-1].'


def test_casse_et_accents():
    assert anon('Rédigé par AWA KONE.') == 'Rédigé par [ÉTUDIANT-1].'
    assert anon('rédigé par awa koné') == 'rédigé par [ÉTUDIANT-1]'
    assert anon("École : inp-hb") == 'École : [ÉCOLE-1]'


def test_prenom_ou_nom_seul():
    assert anon('Koné a mesuré le débit.') == '[ÉTUDIANT-1] a mesuré le débit.'
    assert anon('Merci à Awa.') == 'Merci à [ÉTUDIANT-1].'
    assert anon("Selon Yao, l'eau manque.") == "Selon [ENCADREUR-1], l'eau manque."


def test_mots_courts_et_mots_entiers():
    connus = {'etudiant': 'Al Bé', 'ecole': None, 'encadreur': None, 'telephone': None}
    assert anon('Albert et Bébé, Al et Bé.', connus) == 'Albert et Bébé, Al et Bé.'
    assert anon('Al Bé a écrit.', connus) == '[ÉTUDIANT-1] a écrit.'  # le nom complet, lui, est retiré
    assert anon('La famille Konéba.') == 'La famille Konéba.'


def test_apostrophes_et_tirets():
    connus = {'etudiant': "Aya N'Guessan", 'ecole': None, 'encadreur': 'Kouassi-Yao Ehui', 'telephone': None}
    texte = ("Mémoire d’Aya N’Guessan (NGUESSAN Aya, Aya N'GUESSAN). Encadreur : Kouassi Yao Ehui, "
             "M. Kouassi–Yao, ou Kouassi seul.")
    resultat = anon(texte, connus)
    for reste in ('Guessan', 'GUESSAN', 'Aya', 'Kouassi', 'Ehui'):
        assert reste not in resultat, (reste, resultat)
    assert resultat.startswith('Mémoire d’[ÉTUDIANT-')


def test_titres_et_particules_jamais_seuls():
    connus = {'etudiant': 'Jean de la Fontaine', 'ecole': None, 'encadreur': 'Pr. Kouamé', 'telephone': None}
    texte = 'Le Pr. Diallo et le Pr. Kouamé ; la thèse de la ville, du Professeur Kouamé.'
    assert anon(texte, connus) == ('Le Pr. Diallo et le [ENCADREUR-1] ; la thèse de la ville, '
                                   'du Professeur [ENCADREUR-2].')


def test_reinjection_garde_la_forme_exacte():
    texte = 'Awa Koné cite Koné (2018) et remercie AWA.'
    anonyme, table = anonymiser(texte, CONNUS)
    assert 'Koné' not in anonyme and 'AWA' not in anonyme
    assert reinjecter(anonyme, table) == texte
    assert reinjecter('Selon [ÉTUDIANT]', table) == 'Selon Awa Koné'  # repère sans numéro : valeur complète


def test_emails_et_telephones():
    texte = ('Écrire à a.b@x.ci ou au +225 07 00 00 00 00, au 07 00 00 00 00, au 0700000000 '
             'ou au 05.11.22.33.44, bureau 27 22 44 55 66. En 2024, 34 pages et 1 250 000 FCFA.')
    attendu = ('Écrire à [E-MAIL] ou au [TÉLÉPHONE], au [TÉLÉPHONE], au [TÉLÉPHONE] '
               'ou au [TÉLÉPHONE], bureau [TÉLÉPHONE]. En 2024, 34 pages et 1 250 000 FCFA.')
    assert anon(texte) == attendu


def test_numero_connu_meme_mal_groupe():
    connus = {'etudiant': None, 'ecole': None, 'encadreur': None, 'telephone': '+2250758123456'}
    for ecrit in ('07 581 234 56', '+225 0758-123-456', '00225 07 58 12 34 56', '075 812 3456'):
        assert anon(f'Appeler le {ecrit} demain.', connus) == 'Appeler le [TÉLÉPHONE] demain.', ecrit
    # un tableau de mesures n'est pas pris pour un numéro
    assert anon('Débits : 27 3 14 22 9 10 15 2.', CONNUS) == 'Débits : 27 3 14 22 9 10 15 2.'


def test_reinjecter():
    _, table = anonymiser('Awa Koné, INP-HB, Dr Yao', CONNUS)
    valeur = {'titre': 'Soutenance de [ÉTUDIANT-1]', 'meta': {'ecole': '[ÉCOLE-1]', 'contact': '[E-MAIL]'},
              'puces': ['[ENCADREUR-1] a validé', '[TÉLÉPHONE]'], 'pages': 34, 'ok': True, 'rien': None}
    assert reinjecter(valeur, table) == {
        'titre': 'Soutenance de Awa Koné', 'meta': {'ecole': 'INP-HB', 'contact': '[E-MAIL]'},
        'puces': ['Dr Yao a validé', '[TÉLÉPHONE]'], 'pages': 34, 'ok': True, 'rien': None}


def test_connus_vides():
    connus = {'etudiant': None, 'ecole': '', 'encadreur': '  ', 'telephone': None}
    texte, table = anonymiser('Texte sans rien de connu.', connus)
    assert texte == 'Texte sans rien de connu.'
    assert reinjecter('[ÉCOLE]', table) == '[ÉCOLE]'


def test_document_entier_une_seule_table():
    doc = DocumentExtrait('docx', 2, [Bloc(1, 'paragraphe', 1, 'Rédigé par Awa'),
                                      Bloc(2, 'paragraphe', 2, 'Koné remercie Awa'),
                                      Bloc(3, 'tableau', 2, lignes=[['Nom', 'Awa Koné']])],
                          ['Rédigé par Awa', 'Koné remercie Awa Awa Koné'])
    anonyme, table = anonymiser_document(doc, CONNUS)
    assert anonyme.blocs[0].texte == 'Rédigé par [ÉTUDIANT-1]'
    assert anonyme.blocs[1].texte.endswith('[ÉTUDIANT-1]')  # même repère dans un autre bloc
    assert anonyme.blocs[2].lignes[0][0] == 'Nom' and anonyme.blocs[2].lignes[0][1].startswith('[ÉTUDIANT-')
    assert 'Awa' not in json.dumps(anonyme.vers_dict(), ensure_ascii=False)
    assert doc.blocs[0].texte == 'Rédigé par Awa'  # l'original n'est pas modifié
    assert reinjecter(anonyme.blocs[1].texte, table) == 'Koné remercie Awa'


def test_bloc_qui_finit_et_bloc_qui_commence_ne_se_collent_pas():
    doc = DocumentExtrait('docx', 1, [Bloc(1, 'paragraphe', 1, 'Fin : Awa'),
                                      Bloc(2, 'paragraphe', 1, 'Koné débute')], [''])
    anonyme, _ = anonymiser_document(doc, CONNUS)
    assert [b.texte for b in anonyme.blocs] == ['Fin : [ÉTUDIANT-1]', '[ÉTUDIANT-2] débute']


def test_connus_de_la_commande():
    from types import SimpleNamespace
    c = SimpleNamespace(nom_etudiant='Awa Koné', ecole='INP-HB', encadreur='Dr Yao', whatsapp='+2250700000000')
    assert connus_de(c) == CONNUS
