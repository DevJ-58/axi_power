import json

from extraction.modele import Bloc, DocumentExtrait
from extraction.structure import Partie
from moteur.ia import IASimulee, demander
from moteur.resume import CONSIGNE_RESUME, MOTS_MAX, SCHEMA_RESUME, morceaux, verifier_resume

# Texte fictif.
DOC = DocumentExtrait('docx', 4, [
    Bloc(0, 'titre', 1, 'Introduction', niveau=1),
    Bloc(1, 'titre', 2, 'Méthode', niveau=1),
    Bloc(2, 'paragraphe', 2, 'Nous avons mesuré 1 250 litres par jour.'),
    Bloc(3, 'tableau', 3, lignes=[['A', 'B'], ['10', '20']]),
    Bloc(4, 'titre', 4, 'Résultats', niveau=1),
], ['Introduction', 'Méthode Nous avons mesuré 1 250 litres par jour.', 'A B 10 20', 'Résultats'])
METHODE = Partie('Méthode', 1, 1, 3, (2, 3), 9)


def test_morceaux_pages_et_tableau():
    (texte,) = morceaux(DOC, METHODE)
    assert '[p. 2] Méthode' in texte and '[p. 2] Nous avons mesuré' in texte
    assert '[p. 3]' in texte and 'A | B' in texte and '10 | 20' in texte
    assert 'Introduction' not in texte and 'Résultats' not in texte


def test_morceaux_coupes_a_6000_mots():
    blocs = [Bloc(i, 'paragraphe', i + 1, ' '.join(['mot'] * 2000)) for i in range(5)]
    doc = DocumentExtrait('pdf', 5, blocs, [''] * 5)
    parts = morceaux(doc, Partie('P', 1, 0, 4, (1, 5), 10000))
    assert MOTS_MAX == 6000
    assert [t.count('mot') for t in parts] == [6000, 4000]


def test_verifier_resume():
    v = verifier_resume(DOC, METHODE)
    bon = {'idees': [{'texte': 'Mesure du débit', 'pages': [2]}],
           'chiffres': [{'valeur': '1250', 'sens': 'litres par jour', 'page': 2}]}
    assert v(bon) is None
    assert v({**bon, 'idees': [{'texte': 'x', 'pages': [4]}]})  # page hors de la partie
    assert v({**bon, 'idees': [{'texte': 'x', 'pages': []}]})
    assert v({**bon, 'idees': []})
    assert v({**bon, 'chiffres': [{'valeur': '3 000', 'sens': 'x', 'page': 2}]})  # absent de sa page
    assert v({**bon, 'chiffres': [{'valeur': '1 250', 'sens': 'x', 'page': 3}]})  # pas sur cette page


def test_resume_avec_ia_simulee():
    faux = {'idees': [{'texte': 'x', 'pages': [9]}], 'chiffres': []}
    juste = {'idees': [{'texte': 'Mesure du débit', 'pages': [2, 3]}], 'chiffres': []}
    ia = IASimulee([json.dumps(faux), json.dumps(juste)])
    (texte,) = morceaux(DOC, METHODE)
    assert demander(ia, CONSIGNE_RESUME, texte, SCHEMA_RESUME, verifier=verifier_resume(DOC, METHODE)) == juste


def test_chiffre_d_un_paragraphe_a_cheval_sur_deux_pages():
    doc = DocumentExtrait('docx', 2, [Bloc(0, 'paragraphe', 1, 'Début du texte. Suite : 62 % des parcelles.')],
                          ['Début du texte.', 'Suite : 62 % des parcelles.'])
    v = verifier_resume(doc, Partie('P', 1, 0, 0, (1, 1), 8))
    assert v({'idees': [{'texte': 'x', 'pages': [1]}], 'chiffres': [{'valeur': '62 %', 'sens': 'x', 'page': 1}]}) is None


def test_chiffre_d_une_cellule_coupee_dans_le_pdf():
    """Dans le PDF, une cellule longue est coupée et mêlée à la colonne voisine ; le Word la donne entière."""
    doc = DocumentExtrait('docx', 2, [
        Bloc(0, 'paragraphe', 1, 'Calendrier du projet.'),
        Bloc(1, 'tableau', 2, lignes=[['Période', 'Activité'], ['26 oct. au 1er nov.', 'Exploration du terrain']]),
    ], ['Calendrier du projet.', 'Période Activité 26 oct. au 1er Exploration du terrain nov.'])
    v = verifier_resume(doc, Partie('P', 1, 0, 1, (1, 2), 8))
    idee = [{'texte': 'x', 'pages': [2]}]
    assert v({'idees': idee, 'chiffres': [{'valeur': '26 oct. au 1er nov.', 'sens': 'x', 'page': 2}]}) is None
    assert v({'idees': idee, 'chiffres': [{'valeur': '27 oct.', 'sens': 'x', 'page': 2}]})  # toujours refusé s'il est absent
    assert v({'idees': idee, 'chiffres': [{'valeur': '26 oct. au 1er nov.', 'sens': 'x', 'page': 1}]})  # pas sur cette page
