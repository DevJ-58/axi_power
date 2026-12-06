import pytest

from extraction.pdf import extraire_pdf
from extraction.refus import FichierRefuse
from tests.fabrique_docs import faire_pdf, faire_pdf_image

LONG = ("Les parcelles familiales de la zone d'étude sont arrosées à la main, sans mesure de l'humidité "
        "du sol, ce qui conduit à des apports d'eau mal ajustés aux besoins réels des cultures.")


def test_tableau_avec_lignes_et_legende(tmp_path):
    faire_pdf(tmp_path / 't.pdf', [[('para', LONG),
                                    ('tableau', [['Poste', 'Coût'], ['Pompe', '45 000'], ['Capteur', '12 000']]),
                                    ('legende', 'Tableau 1 : Coûts'), ('para', LONG)]])
    d = extraire_pdf(tmp_path / 't.pdf', tmp_path / 'img')
    tableaux = [b for b in d.blocs if b.type == 'tableau']
    assert len(tableaux) == 1
    t = tableaux[0]
    assert t.lignes == [['Poste', 'Coût'], ['Pompe', '45 000'], ['Capteur', '12 000']]
    assert 'Pompe' in t.texte and t.page == 1
    assert not any(b.type == 'paragraphe' and 'Pompe' in b.texte for b in d.blocs)
    legendes = [b for b in d.blocs if b.type == 'legende']
    assert [l.texte for l in legendes] == ['Tableau 1 : Coûts'] and legendes[0].lie_a == t.id
    assert [b.type for b in d.blocs] == ['paragraphe', 'tableau', 'legende', 'paragraphe']


def test_image_extraite_et_legendee(tmp_path):
    faire_pdf(tmp_path / 'i.pdf', [[('para', LONG)], [('para', LONG), ('image', (300, 200)),
                                                       ('legende', 'Figure 1 : Parcelle'), ('para', LONG)]])
    d = extraire_pdf(tmp_path / 'i.pdf', tmp_path / 'img')
    images = [b for b in d.blocs if b.type == 'image']
    assert len(images) == 1 and images[0].page == 2
    assert (tmp_path / 'img' / images[0].image).is_file() and images[0].image == 'p002_1.png'
    legende = next(b for b in d.blocs if b.type == 'legende')
    assert legende.texte == 'Figure 1 : Parcelle' and legende.lie_a == images[0].id


def test_petite_icone_ignoree(tmp_path):
    faire_pdf(tmp_path / 'p.pdf', [[('para', LONG), ('image', (20, 20)), ('para', LONG)]])
    d = extraire_pdf(tmp_path / 'p.pdf', tmp_path / 'img')
    assert not any(b.type == 'image' for b in d.blocs)


def test_pdf_scanne_refuse(tmp_path):
    faire_pdf_image(tmp_path / 's.pdf', 3)
    with pytest.raises(FichierRefuse) as e:
        extraire_pdf(tmp_path / 's.pdf', tmp_path / 'img')
    assert e.value.raison == 'scanne'


def test_pdf_mixte_accepte(tmp_path):
    faire_pdf_image(tmp_path / 'm.pdf', 5, pages_texte=(1, 2, 4, 5))
    d = extraire_pdf(tmp_path / 'm.pdf', tmp_path / 'img')
    assert d.pages_sans_texte == [3]
    assert not any(b.type == 'image' for b in d.blocs)


def test_plus_de_200_pages(tmp_path):
    faire_pdf(tmp_path / 'g.pdf', [[('para', f'Page {n}')] for n in range(201)], pied_numero=False)
    with pytest.raises(FichierRefuse) as e:
        extraire_pdf(tmp_path / 'g.pdf', tmp_path / 'img')
    assert e.value.raison == 'pages' and '201' in e.value.message
