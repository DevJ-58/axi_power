import pytest

from extraction.pdf import extraire_pdf
from extraction.texte import normaliser
from tests.fabrique_docs import faire_pdf

LONG = ("Les parcelles familiales de la zone d'étude sont arrosées à la main, sans mesure de l'humidité "
        "du sol, ce qui conduit à des apports d'eau mal ajustés aux besoins réels des cultures.")


@pytest.fixture
def doc3(tmp_path):
    faire_pdf(tmp_path / 'm.pdf', [
        [('titre1', 'Sommaire'), ('sommaire', [('Introduction', 2), ('Résultats', 3)])],
        [('titre1', '1. Introduction'), ('para', LONG), ('para', 'Deuxième paragraphe de l\'introduction. ' + LONG),
         ('titre2', '1.1 Contexte'), ('para', 'Le contexte est décrit ici. ' + LONG)],
        [('titre1', '2. Résultats'), ('para', "L'essai montre que 40 % de l'eau est perdue avant la plante. " + LONG)],
    ], entete='Mémoire de licence 2026')
    return extraire_pdf(tmp_path / 'm.pdf', tmp_path / 'img')


def test_titres_et_niveaux(doc3):
    titres = [(b.texte, b.niveau, b.page) for b in doc3.blocs if b.type == 'titre']
    assert titres == [('Sommaire', 1, 1), ('1. Introduction', 1, 2), ('1.1 Contexte', 2, 2), ('2. Résultats', 1, 3)]


def test_entete_et_numeros_retires(doc3):
    assert not any('Mémoire de licence' in b.texte or b.texte.strip().isdigit() for b in doc3.blocs)


def test_lignes_du_sommaire_ignorees(doc3):
    assert not any('....' in b.texte for b in doc3.blocs)
    assert [b.type for b in doc3.blocs if b.page == 1] == ['titre']


def test_paragraphes_avec_page(doc3):
    p = [b for b in doc3.blocs if b.type == 'paragraphe']
    assert len(p) == 4
    assert [x.page for x in p] == [2, 2, 2, 3]
    assert '40 %' in p[-1].texte and p[-1].texte.endswith('besoins réels des cultures.')


def test_textes_pages_complets(doc3):
    assert doc3.pages == 3 and doc3.source == 'pdf'
    assert '40 %' in doc3.textes_pages[2] and 'Mémoire de licence' in doc3.textes_pages[0]


def test_ids_dans_l_ordre(doc3):
    assert [b.id for b in doc3.blocs] == list(range(1, len(doc3.blocs) + 1))


def test_titres_en_gras_sans_taille(tmp_path):
    faire_pdf(tmp_path / 'g.pdf', [[('para', LONG), ('gras', 'Méthodologie'), ('para', LONG)]])
    d = extraire_pdf(tmp_path / 'g.pdf', tmp_path / 'img')
    titres = [b for b in d.blocs if b.type == 'titre']
    assert [t.texte for t in titres] == ['Méthodologie'] and titres[0].niveau >= 1


def test_signets_donnent_le_niveau(tmp_path):
    faire_pdf(tmp_path / 's.pdf', [[('titre1', 'Grand titre'), ('para', LONG), ('titre2', 'Discussion'), ('para', LONG)]],
              signets=[('Grand titre', 1, 1), ('Discussion', 1, 1)])
    d = extraire_pdf(tmp_path / 's.pdf', tmp_path / 'img')
    assert {b.texte: b.niveau for b in d.blocs if b.type == 'titre'} == {'Grand titre': 1, 'Discussion': 1}


def test_coupure_de_mot_recollee(tmp_path):
    faire_pdf(tmp_path / 'c.pdf', [[('lignes', ["Le système d'irri-", 'gation fonctionne seul.'])]])
    d = extraire_pdf(tmp_path / 'c.pdf', tmp_path / 'img')
    assert d.blocs[0].texte == "Le système d'irrigation fonctionne seul."


def test_interligne_large_garde_un_seul_paragraphe(tmp_path):
    # interligne de mémoire (1,5) : les lignes d'un même paragraphe restent ensemble
    faire_pdf(tmp_path / 'i.pdf', [[('lignes', ['Première ligne du paragraphe qui continue', 'sur une deuxième ligne',
                                                'et finit ici.'])]])
    d = extraire_pdf(tmp_path / 'i.pdf', tmp_path / 'img')
    assert len(d.blocs) == 1


def test_normaliser():
    assert normaliser('  Méthodo-\nlogie  GÉNÉRALE ') == 'methodologie generale'


def test_longue_question_en_gras_n_est_pas_un_titre(tmp_path):
    question = ("Comment concevoir une plateforme qui rend lisible la qualité de l'air relevée par les stations "
                "de la ville et qui anticipe les pics de pollution ?")
    faire_pdf(tmp_path / 'q.pdf', [[('titre1', '1. Problématique'), ('para', LONG), ('gras', question), ('para', LONG)]])
    d = extraire_pdf(tmp_path / 'q.pdf', tmp_path / 'img')
    assert [b.texte for b in d.blocs if b.type == 'titre'] == ['1. Problématique']
    assert any(b.type == 'paragraphe' and b.texte.startswith('Comment concevoir') and b.gras for b in d.blocs)


def test_amorce_en_gras_avec_deux_points_n_est_pas_un_titre(tmp_path):
    faire_pdf(tmp_path / 'a.pdf', [[('titre1', '2. Objectifs'), ('gras', 'Objectifs spécifiques :'), ('para', LONG)]])
    d = extraire_pdf(tmp_path / 'a.pdf', tmp_path / 'img')
    assert [b.texte for b in d.blocs if b.type == 'titre'] == ['2. Objectifs']
