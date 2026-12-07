from extraction.modele import Bloc, DocumentExtrait
from extraction.structure import PLANS_MODELES, structurer


def doc_titres(titres, mots_par_para=5, debut=None):
    """Un titre de niveau 1 suivi d'un paragraphe, une page par titre."""
    blocs = []
    if debut:
        blocs.append(Bloc(1, 'paragraphe', 1, debut))
    for n, t in enumerate(titres, 1):
        blocs.append(Bloc(len(blocs) + 1, 'titre', n, t, niveau=1))
        blocs.append(Bloc(len(blocs) + 1, 'paragraphe', n, ' '.join(['mot'] * mots_par_para)))
    return DocumentExtrait('pdf', len(titres), blocs, [''] * len(titres), [])


def test_memoire_methodologie_manquante():
    s = structurer(doc_titres(['Remerciements', 'Introduction générale', 'I. Revue de la littérature',
                               'II. Résultats', 'III. Discussion', 'Conclusion', 'Bibliographie']), 'memoire')
    assert s.manquantes == ['Méthodologie']
    assert [p.hors_presentation for p in s.parties if p.titre in ('Remerciements', 'Bibliographie')] == [True, True]
    assert [p.role for p in s.parties] == [None, 'introduction', 'cadre', 'resultats', 'discussion', 'conclusion', None]
    assert s.type_document == 'memoire'


def test_anglais_reconnu():
    s = structurer(doc_titres(['Introduction', 'Literature review', 'Methodology', 'Results', 'Discussion',
                               'Conclusion']), 'memoire')
    assert s.manquantes == []


def test_resume_et_abstract_gardes_hors_presentation():
    s = structurer(doc_titres(['Résumé', 'Abstract', 'Introduction', 'Annexes']), 'expose')
    assert [(p.titre, p.hors_presentation) for p in s.parties] == [
        ('Résumé', True), ('Abstract', True), ('Introduction', False), ('Annexes', True)]
    assert s.manquantes == ['Développement', 'Conclusion']


def test_expose_sans_role_compte_comme_developpement():
    s = structurer(doc_titres(['Introduction', 'I. Les causes de la sécheresse', 'II. Les solutions locales',
                               'Conclusion']), 'expose')
    assert s.manquantes == []
    assert [p.role for p in s.parties] == ['introduction', 'developpement', 'developpement', 'conclusion']


def test_stage_structure_d_accueil():
    s = structurer(doc_titres(['Introduction', "Chapitre 1 : Présentation de la structure d'accueil",
                               'Chapitre 2 : Déroulement du stage', 'Conclusion']), 'rapport_stage')
    assert [p.role for p in s.parties] == ['introduction', 'structure', 'activites', 'conclusion']
    assert s.manquantes == ['Apports et difficultés']


def test_projet_plan():
    s = structurer(doc_titres(['Contexte', 'Objectifs du projet', 'Solution proposée', 'Budget et planning']), 'projet')
    assert s.manquantes == ['Conclusion']


def test_texte_avant_le_premier_titre():
    s = structurer(doc_titres(['Introduction', 'Conclusion'], debut='Université Félix Houphouët-Boigny'), 'expose')
    assert s.parties[0].titre == 'Début du document' and s.parties[0].premier_bloc == 1
    assert s.parties[0].role is None and not s.parties[0].hors_presentation


def test_mots_et_pages_par_partie():
    doc = DocumentExtrait('pdf', 4, [
        Bloc(1, 'titre', 1, 'Introduction', niveau=1),
        Bloc(2, 'paragraphe', 1, 'un deux trois'),
        Bloc(3, 'titre', 2, '1.1 Contexte', niveau=2),
        Bloc(4, 'paragraphe', 3, 'quatre cinq'),
        Bloc(5, 'titre', 4, 'Conclusion', niveau=1),
        Bloc(6, 'paragraphe', 4, 'six'),
    ], [''] * 4, [])
    s = structurer(doc, 'memoire')
    intro, conclu = s.parties
    assert (intro.premier_bloc, intro.dernier_bloc, intro.pages, intro.mots) == (1, 4, (1, 3), 8)
    assert (conclu.premier_bloc, conclu.dernier_bloc, conclu.pages, conclu.mots) == (5, 6, (4, 4), 2)


def test_niveau_le_plus_haut_present():
    doc = DocumentExtrait('pdf', 2, [Bloc(1, 'titre', 1, 'Introduction', niveau=2), Bloc(2, 'paragraphe', 1, 'a'),
                                     Bloc(3, 'titre', 2, 'Conclusion', niveau=2), Bloc(4, 'paragraphe', 2, 'b')],
                          ['', ''], [])
    assert [p.titre for p in structurer(doc, 'expose').parties] == ['Introduction', 'Conclusion']


def test_vers_dict_et_plans():
    assert set(PLANS_MODELES) == {'memoire', 'rapport_stage', 'expose', 'projet'}
    d = structurer(doc_titres(['Introduction']), 'expose').vers_dict()
    assert d['parties'][0]['role'] == 'introduction' and d['parties'][0]['pages'] == (1, 1)


def test_titre_du_document_seul_au_niveau_1():
    # le titre du document est le seul de niveau 1 : on découpe sur le niveau 2
    blocs = [Bloc(1, 'titre', 1, 'Cahier des charges', niveau=1)]
    for t in ('Contexte', 'Objectifs', 'Conclusion'):
        blocs += [Bloc(len(blocs) + 1, 'titre', 1, t, niveau=2), Bloc(len(blocs) + 2, 'paragraphe', 1, 'texte')]
    s = structurer(DocumentExtrait('pdf', 1, blocs, [''], []), 'projet')
    assert [p.titre for p in s.parties] == ['Début du document', 'Contexte', 'Objectifs', 'Conclusion']
    assert s.parties[0].premier_bloc == 1 and s.parties[0].dernier_bloc == 1


def test_role_trouve_dans_un_sous_titre():
    blocs = [Bloc(1, 'titre', 1, '1. Contexte et problématique', niveau=1),
             Bloc(2, 'titre', 1, '2. Présentation du projet', niveau=1),
             Bloc(3, 'titre', 1, '2.1 Objectifs', niveau=2),
             Bloc(4, 'titre', 2, '3. Organisation', niveau=1),
             Bloc(5, 'titre', 2, '3.1 Planning et jalons', niveau=2),
             Bloc(6, 'titre', 2, 'Annexe A. Solution technique', niveau=1),
             Bloc(7, 'titre', 2, '4. Conclusion', niveau=1)]
    s = structurer(DocumentExtrait('pdf', 2, blocs, ['', ''], []), 'projet')
    assert s.manquantes == ['Solution proposée']  # un sous-titre d'annexe ne compte pas


def test_resultats_et_discussion_remplit_deux_roles():
    s = structurer(doc_titres(['Introduction', 'Revue de littérature', 'Méthodologie', 'Résultats et discussion',
                               'Conclusion']), 'memoire')
    assert s.manquantes == []


def test_pages_anglaises_hors_presentation():
    s = structurer(doc_titres(['Dedication', 'Acknowledgements', 'Table of contents', 'List of figures',
                               'Introduction', 'Conclusion', 'Bibliography', 'Appendices']), 'expose')
    assert [p.titre for p in s.parties if not p.hors_presentation] == ['Introduction', 'Conclusion']


def test_stage_en_anglais():
    s = structurer(doc_titres(['Introduction', 'Company presentation', 'Internship activities', 'Skills acquired',
                               'Conclusion']), 'rapport_stage')
    assert s.manquantes == []


def test_page_de_garde_en_grand_ne_mange_pas_le_document():
    blocs = [Bloc(1, 'titre', 1, 'MEMOIRE DE FIN D ETUDES', niveau=1)]
    for t in ('Introduction', 'Revue de littérature', 'Méthodologie', 'Résultats', 'Discussion', 'Conclusion'):
        blocs += [Bloc(len(blocs) + 1, 'titre', 2, t, niveau=2), Bloc(len(blocs) + 2, 'paragraphe', 2, 'texte')]
    assert structurer(DocumentExtrait('pdf', 2, blocs, ['', ''], []), 'memoire').manquantes == []


def test_types_du_site_tous_connus():
    # le site enregistre ces types (écran 2) : l'analyse doit connaître chacun
    from serveur.informations import TYPES
    assert set(TYPES) == set(PLANS_MODELES)
