import json
from pathlib import Path

from extraction.modele import Bloc, DocumentExtrait
from extraction.structure import Partie, Structure
from moteur.formes import LIMITES
from moteur.ia import IASimulee, demander
from moteur.remplir import (MOTS_MAX_ENTREE, SCHEMA_REMPLIR, consigne_remplir, diapos_finales, ressources_partie,
                            texte_partie, verifier_remplir)
from moteur.repartition import PartiePlan

# Document fictif de 2 pages : un paragraphe à cheval, un tableau, une image.
DOC = DocumentExtrait('docx', 2, [
    Bloc(0, 'titre', 1, 'Résultats', niveau=1),
    Bloc(1, 'paragraphe', 1, 'Le débit moyen est de 12,5 litres. Il atteint 14 litres en mars.'),
    Bloc(2, 'tableau', 2, lignes=[['Mois', 'Débit'], ['Jan', '12,5'], ['Mars', '14']]),
    Bloc(3, 'image', 2, image='img1.png'),
    Bloc(4, 'legende', 2, 'Figure 1 : le canal', lie_a=3),
], ['Résultats Le débit moyen est de 12,5 litres.', 'Il atteint 14 litres en mars. Mois Débit Jan 12,5 Mars 14'])
STRUCTURE = Structure('memoire', [Partie('Résultats', 1, 0, 4, (1, 2), 30, role='resultats')], [])
PARTIE = PartiePlan(['Résultats'], [0], (1, 2), 30, 2)
PLAN = {'titre': 'Le débit monte', 'accroche': 'a', 'titres_document': ['Résultats'], 'pages': [1, 2],
        'diapos': [{'titre': 'Un débit de 12,5 litres', 'pages': [1]}, {'titre': 'Le tableau des mois', 'pages': [2]}]}
TABLE = {'[ÉTUDIANT-1]': 'Marie-Christine Kouadio-Ehouman'}
MOTS = 20


def notes(n=MOTS):
    return ' '.join(['parle'] * n)


def diapo_puces(titre='Un débit de 12,5 litres', texte='Le débit moyen mesuré.', note=None):
    return {'forme': 'points_cles', 'titre': titre, 'notes': note or notes(),
            'contenu': {'puces': [{'titre': 'Débit', 'texte': texte}, {'titre': 'Mars', 'texte': 'Il monte.'}]}}


def diapo_tableau():
    return {'forme': 'tableau', 'titre': 'Le tableau des mois', 'notes': notes(),
            'contenu': {'tableau': 2, 'rangees': [1, 2], 'colonnes': [0, 1]}}


def reponse(*diapos):
    return {'diapos': list(diapos)}


R = ressources_partie(DOC, STRUCTURE, PARTIE)


def verifier():
    return verifier_remplir(PLAN, R, DOC, TABLE, MOTS)


def test_texte_partie_annonce_tableaux_et_images():
    texte = texte_partie(DOC, STRUCTURE, PARTIE, PLAN)
    assert '[p. 1] Le débit moyen' in texte
    assert '[tableau 2, p. 2]' in texte and '1 : Jan | 12,5' in texte
    assert '[image 3, p. 2 : Figure 1 : le canal]' in texte


def test_texte_partie_reduit_si_trop_long():
    long = DocumentExtrait('pdf', 2, [Bloc(0, 'paragraphe', 1, 'mot ' * 10000), Bloc(1, 'paragraphe', 2, 'mot ' * 10000)],
                           ['', ''])
    s = Structure('memoire', [Partie('P', 1, 0, 1, (1, 2), 20000)], [])
    plan = {**PLAN, 'diapos': [{'titre': 't', 'pages': [1, 2]}]}
    texte = texte_partie(long, s, PartiePlan(['P'], [0], (1, 2), 20000, 1), plan)
    assert len(texte.split()) <= MOTS_MAX_ENTREE + 10


def test_reponse_juste_acceptee():
    assert verifier()(reponse(diapo_puces(), diapo_tableau())) is None


def test_verifier_nombre_de_diapos():
    assert verifier()(reponse(diapo_puces()))


def test_verifier_longueur_apres_noms():
    titre = '[ÉTUDIANT-1] ' + 'x' * (LIMITES['titre'] - 20)
    assert len(titre) <= LIMITES['titre']
    assert verifier()(reponse(diapo_puces(titre=titre), diapo_tableau()))  # le vrai nom fait dépasser


def test_notes_hors_budget_refusees():
    assert verifier()(reponse(diapo_puces(note=notes(3)), diapo_tableau()))


def test_chiffre_juste_accepte_page_suivante():
    # « 14 » est écrit page 2, la diapo cite la page 1 : un paragraphe peut chevaucher deux pages
    assert verifier()(reponse(diapo_puces(texte='Il atteint 14 litres.'), diapo_tableau())) is None


def test_chiffre_inconnu_redemande_puis_bloque(tmp_path):
    fausse = reponse(diapo_puces(texte='Le débit atteint 99 litres.'), diapo_tableau())
    ia = IASimulee([json.dumps(fausse)] * 3)
    v = verifier()
    resultat = demander(ia, consigne_remplir('fr', ['points_cles', 'tableau'], MOTS),
                        texte_partie(DOC, STRUCTURE, PARTIE, PLAN), SCHEMA_REMPLIR, verifier=v)
    assert ia.reponses == []  # 3 essais consommés, accepté au 3e
    diapos = diapos_finales(resultat, PLAN, R, DOC, Path(tmp_path))
    assert diapos[0]['bloquee'] == {'raison': 'chiffre_inconnu', 'nombres': ['99']}
    assert 'bloquee' not in diapos[1] and diapos[1]['lignes'] == [['Mois', 'Débit'], ['Jan', '12,5'], ['Mars', '14']]
    assert diapos[0]['source'] == 'p. 1' and diapos[0]['notes'] == notes()


def test_consigne_dans_la_langue():
    assert 'anglais' in consigne_remplir('en', ['points_cles'], 100)
    assert '100 mots' in consigne_remplir('fr', ['points_cles'], 100)


def test_chiffre_tolere_au_dernier_essai_meme_apres_json_invalide(tmp_path):
    # 1er essai : JSON coupé (le vérificateur n'est pas appelé) ; le 3e essai doit quand même tolérer le chiffre
    fausse = json.dumps(reponse(diapo_puces(texte='Le débit atteint 99 litres.'), diapo_tableau()))
    ia = IASimulee(['{"diapos": [', fausse, fausse])
    resultat = demander(ia, 'c', 'doc', SCHEMA_REMPLIR, verifier=verifier())
    assert diapos_finales(resultat, PLAN, R, DOC, Path(tmp_path))[0]['bloquee']['nombres'] == ['99']


def test_longueur_reelle_des_reperes_annoncee():
    c = consigne_remplir('fr', ['points_cles'], 100, TABLE)
    assert '[ÉTUDIANT-1]' in c and str(len(TABLE['[ÉTUDIANT-1]'])) in c
    titre = '[ÉTUDIANT-1] ' + 'x' * (LIMITES['titre'] - 20)
    message = verifier()(reponse(diapo_puces(titre=titre), diapo_tableau()))
    assert str(len(titre.replace('[ÉTUDIANT-1]', TABLE['[ÉTUDIANT-1]']))) in message
