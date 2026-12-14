"""Édition du plan par l'étudiant : mêmes contrôles que pour l'IA (document fictif, sans base)."""
import copy
import json

import pytest
from PIL import Image

from extraction.modele import Bloc, DocumentExtrait
from moteur import edition
from moteur.soutenance import PALETTES, POLICES

PAGES = ["Introduction. Près de 40 % de l'eau est perdue avant les racines.",
         'Le rendement atteint 12 kg par planche. Mois Débit Janvier 120 Février 135 Mars 150',
         'La parcelle mesure 250 m2 et se trouve près du canal.',
         'Conclusion. Comment irriguer mieux ?']
TABLEAU = [['Mois', 'Débit'], ['Janvier', '120'], ['Février', '135'], ['Mars', '150']]


def document() -> DocumentExtrait:
    blocs = [Bloc(0, 'paragraphe', 1, PAGES[0]), Bloc(1, 'paragraphe', 2, PAGES[1].split(' Mois')[0]),
             Bloc(2, 'tableau', 2, lignes=TABLEAU), Bloc(3, 'image', 3, image='img1.png'),
             Bloc(4, 'legende', 3, 'Photo de la parcelle', lie_a=3), Bloc(5, 'paragraphe', 3, PAGES[2]),
             Bloc(6, 'image', 1, image='img0.png'), Bloc(7, 'paragraphe', 4, PAGES[3])]
    return DocumentExtrait('docx', 4, blocs, PAGES)


def diapos_partie_1(dossier='C:/donnees/X/images'):
    return [
        {'type': 'points_cles', 'titre': 'Perdre moins d’eau', 'notes': 'On perd 40 % de l’eau.', 'source': 'p. 1',
         'puces': [{'titre': 'Constat', 'texte': '40 % perdus'}, {'titre': 'Cause', 'texte': 'Évaporation'}]},
        {'type': 'chiffres_cles', 'titre': 'Les chiffres', 'notes': '', 'source': 'p. 1-2',
         'valeurs': [{'valeur': '40 %', 'libelle': 'eau perdue'}, {'valeur': '12 kg', 'libelle': 'par planche'}]},
        {'type': 'tableau', 'titre': 'Le débit', 'notes': '', 'source': 'p. 2', 'lignes': copy.deepcopy(TABLEAU[:3])},
    ]


def diapos_partie_2(dossier='C:/donnees/X/images'):
    return [
        {'type': 'graphique', 'titre': 'Débit par mois', 'notes': '', 'source': 'p. 2', 'forme': 'colonnes',
         'categories': ['Janvier', 'Février', 'Mars'], 'valeurs': [120.0, 135.0, 150.0], 'serie': 'Débit'},
        {'type': 'texte_image', 'titre': 'La parcelle', 'notes': '', 'source': 'p. 3', 'texte': 'Une parcelle de 250 m2.',
         'image': f'{dossier}/img1.png', 'legende': 'Photo de la parcelle'},
        {'type': 'question', 'titre': '', 'notes': '', 'source': 'p. 4', 'texte': 'Comment irriguer mieux ?',
         'sous_texte': 'La question du mémoire'},
    ]


def soutenance(dossier='C:/donnees/X/images') -> dict:
    return {'langue': 'fr', 'palette': dict(PALETTES['rouge']), 'polices': dict(POLICES), 'trame': 'courte',
            'meta': {'type': 'Soutenance', 'titre': 'Irriguer juste', 'titre_court': 'Irriguer juste',
                     'auteur': 'Awa Koné', 'ecole': 'École', 'encadreur': ''},
            'parties': [{'titre': 'Le constat', 'accroche': 'Ce qu’on voit', 'diapos': diapos_partie_1(dossier)},
                        {'titre': 'La solution', 'accroche': '', 'diapos': diapos_partie_2(dossier)}],
            'conclusion': {'phrase': 'Chaque goutte compte.', 'bilan': ['Moins de pertes'], 'perspectives': []},
            'notes_fixes': {'couverture': 'Bonjour.', 'sommaire': '', 'intercalaires': ['', '']}, 'merci': {}}


def analyse() -> dict:
    return {'manquantes': ['Discussion'], 'ecart': None,
            'plan': {'parties': [{'pages': [1, 2], 'diapos': [{'pages': [1]}, {'pages': [1, 2]}, {'pages': [2]}]},
                                 {'pages': [2, 4], 'diapos': [{'pages': [2]}, {'pages': [3]}, {'pages': [4]}]}]}}


@pytest.fixture
def plan():
    return edition.plan_depuis(soutenance(), analyse())


def diapo(plan, ident):
    return next(d for p in plan['parties'] for d in p['diapos'] if d['id'] == ident)


def permises(k=1):
    return edition.images_permises(document(), [[1, 2], [2, 4]][k], [])


def test_plan_depuis_ids_pages_et_noms_d_images(plan):
    assert plan['version'] == 1 and plan['valide'] is False
    assert [d['id'] for p in plan['parties'] for d in p['diapos']] == ['d1', 'd2', 'd3', 'd4', 'd5', 'd6']
    assert diapo(plan, 'd2')['pages'] == [1, 2] and plan['parties'][1]['pages'] == [2, 4]
    assert diapo(plan, 'd5')['image'] == 'img1.png'
    assert all('source' not in d for p in plan['parties'] for d in p['diapos'])
    assert plan['conclusion']['phrase'] == 'Chaque goutte compte.' and plan['notes_fixes']['couverture'] == 'Bonjour.'


def test_images_permises():
    assert permises(1) == [{'nom': 'img1.png', 'page': 3, 'legende': 'Photo de la parcelle'}]
    assert [i['nom'] for i in edition.images_permises(document(), [2, 4], ['img0.png'])] == ['img1.png', 'img0.png']


def test_diapo_d_origine_acceptee_telle_quelle(plan):
    doc = document()
    for p, k in zip(plan['parties'], (0, 1)):
        for d in p['diapos']:
            assert edition.erreurs_diapo(copy.deepcopy(d), d, doc, permises(k)) == {}, d['type']


def test_chiffre_ajoute_dans_les_notes_refuse(plan):
    d = copy.deepcopy(diapo(plan, 'd1'))
    d['notes'] = 'Et 45 % des parcelles sont touchées.'
    erreurs = edition.erreurs_diapo(d, diapo(plan, 'd1'), document(), permises(0))
    assert '45' in erreurs['chiffres'] and 'p. 1' in erreurs['chiffres']


def test_chiffre_de_la_page_suivante_accepte(plan):
    d = copy.deepcopy(diapo(plan, 'd1'))
    d['puces'][1]['texte'] = '12 kg par planche'
    assert edition.erreurs_diapo(d, diapo(plan, 'd1'), document(), permises(0)) == {}


def test_texte_trop_long_et_bornes(plan):
    origine = diapo(plan, 'd1')
    d = copy.deepcopy(origine)
    d['puces'][0]['texte'] = 'x' * 81
    assert 'puces.0.texte' in edition.erreurs_diapo(d, origine, document(), permises(0))
    d = copy.deepcopy(origine)
    d['puces'] = [{'titre': 'a', 'texte': 'b'}] * 6
    assert 'puces' in edition.erreurs_diapo(d, origine, document(), permises(0))
    d = copy.deepcopy(origine)
    d['titre'] = '  '
    assert 'titre' in edition.erreurs_diapo(d, origine, document(), permises(0))
    d = copy.deepcopy(origine)
    d['type'] = 'cycle'
    assert edition.erreurs_diapo(d, origine, document(), permises(0))


def test_tableau_retirer_rangee_ok_ajouter_refuse(plan):
    origine = diapo(plan, 'd3')
    d = copy.deepcopy(origine)
    d['lignes'] = d['lignes'][:2]
    assert edition.erreurs_diapo(d, origine, document(), permises(0)) == {}
    d['lignes'] = TABLEAU  # une rangée de plus qu'à l'origine
    assert 'lignes' in edition.erreurs_diapo(d, origine, document(), permises(0))
    d['lignes'] = [['Mois', 'Débit'], ['Janvier']]
    assert 'lignes' in edition.erreurs_diapo(d, origine, document(), permises(0))


def test_graphique_valeur_inventee_refusee(plan):
    origine = diapo(plan, 'd4')
    d = copy.deepcopy(origine)
    d['valeurs'][0] = 999
    assert '999' in edition.erreurs_diapo(d, origine, document(), permises(1))['chiffres']
    d = copy.deepcopy(origine)
    d['categories'], d['valeurs'] = d['categories'][:2], d['valeurs'][:2]
    assert edition.erreurs_diapo(d, origine, document(), permises(1)) == {}
    d['valeurs'] = ['beaucoup', 135]
    assert 'valeurs' in edition.erreurs_diapo(d, origine, document(), permises(1))


def test_image_hors_partie_refusee(plan):
    origine = diapo(plan, 'd5')
    d = copy.deepcopy(origine)
    d['image'] = 'img0.png'
    assert 'image' in edition.erreurs_diapo(d, origine, document(), permises(1))
    d['image'] = '../extrait.json'
    assert 'image' in edition.erreurs_diapo(d, origine, document(), permises(1))


def test_question_texte_non_modifiable(plan):
    origine = diapo(plan, 'd6')
    d = copy.deepcopy(origine)
    d['texte'] = 'Comment arroser ?'
    assert 'texte' in edition.erreurs_diapo(d, origine, document(), permises(1))


def test_preparer_garde_pages_et_remet_la_legende(plan):
    origine = diapo(plan, 'd5')
    envoyee = {**copy.deepcopy(origine), 'pages': [1, 2, 3, 4], 'legende': 'inventée', 'intrus': 1}
    propre = edition.preparer_diapo(envoyee, origine, permises(1))
    assert propre['pages'] == [3] and propre['legende'] == 'Photo de la parcelle' and 'intrus' not in propre


def test_partie_conclusion_notes_fixes():
    doc = document()
    assert edition.erreurs_partie({'titre': 'x' * 71, 'accroche': ''}, doc) == {'titre': edition.erreurs_partie(
        {'titre': 'x' * 71, 'accroche': ''}, doc)['titre']}
    assert 'titre' in edition.erreurs_partie({'titre': ' ', 'accroche': ''}, doc)
    assert edition.erreurs_conclusion({'phrase': 'Fin.', 'bilan': ['a'] * 5, 'perspectives': []}, doc)
    assert 'chiffres' in edition.erreurs_conclusion({'phrase': 'Gain de 37 %.', 'bilan': [], 'perspectives': []}, doc)
    assert edition.erreurs_conclusion({'phrase': 'On perd 40 %.', 'bilan': [], 'perspectives': []}, doc) == {}
    assert 'chiffres' in edition.erreurs_notes_fixes({'couverture': '77 %', 'sommaire': '', 'intercalaires': ['', '']},
                                                     doc, 2)
    assert 'intercalaires' in edition.erreurs_notes_fixes({'couverture': '', 'sommaire': '', 'intercalaires': ['']},
                                                          doc, 2)


def test_alertes_par_id(plan):
    diapo(plan, 'd2')['bloquee'] = {'raison': 'chiffre_inconnu', 'nombres': ['99']}
    plan['parties'][1]['diapos'].append({**copy.deepcopy(diapo(plan, 'd4')), 'id': 'd7'})
    alertes = edition.alertes_plan(plan, analyse())
    types = [(a['type'], a['diapo']) for a in alertes]
    assert ('chiffre_inconnu', 'd2') in types and ('doublon', 'd7') in types and ('manquante', None) in types


def test_soutenance_finale_passe_le_generateur(tmp_path, plan):
    from generateur.construire import charger
    images = tmp_path / 'images'
    images.mkdir()
    Image.new('RGB', (40, 30), 'white').save(images / 'img1.png')
    del plan['parties'][0]['diapos'][1]  # suppression
    plan['parties'][1]['diapos'].reverse()  # réordonnancement
    finale = edition.soutenance_finale(soutenance(), plan, images)
    texte = json.dumps(finale)
    assert '"pages"' not in texte and '"bloquee"' not in texte
    # l'id reste : un texte trop long pour sa diapo est rattaché à l'élément du plan
    assert [d['id'] for d in finale['parties'][0]['diapos']] == [d['id'] for d in plan['parties'][0]['diapos']]
    assert finale['parties'][0]['diapos'][1]['source'] == 'p. 2'
    assert finale['parties'][1]['diapos'][1]['image'] == str(images / 'img1.png')
    assert finale['meta']['auteur'] == 'Awa Koné'
    chemin = tmp_path / 'soutenance.json'
    chemin.write_text(json.dumps(finale, ensure_ascii=False), encoding='utf-8')
    assert charger(chemin)['parties'][1]['diapos'][0]['type'] == 'question'


def test_formes_decrites():
    assert set(edition.FORMES) == {'points_cles', 'chiffres_cles', 'processus', 'cycle', 'avant_apres', 'question',
                                   'tableau', 'graphique', 'texte_image', 'galerie'}
    puces = edition.FORMES['points_cles'][0]
    assert puces['cle'] == 'puces' and (puces['min'], puces['max']) == (2, 5)


def test_tableau_et_graphique_inchanges_hors_pages_acceptes(plan):
    """Les cellules viennent du document : inchangées, elles ne sont pas recontrôlées (même hors des pages)."""
    origine = diapo(plan, 'd3')
    origine['pages'] = [4]  # le tableau est page 2, l'IA a cité la page 4
    origine['lignes'] = [['Mois', 'Débit'], ['Janvier', '12,50'], ['Février', '135']]
    d = copy.deepcopy(origine)
    d['titre'] = 'Le débit mesuré'
    assert edition.erreurs_diapo(d, origine, document(), permises(0)) == {}
    d['lignes'][1][1] = '777'
    assert '777' in edition.erreurs_diapo(d, origine, document(), permises(0))['chiffres']
    g = diapo(plan, 'd4')
    g['pages'], g['valeurs'] = [4], [12.5, 135.0, 150.0]
    d = copy.deepcopy(g)
    assert edition.erreurs_diapo(d, g, document(), permises(1)) == {}
    d['valeurs'][0] = 888
    assert '888' in edition.erreurs_diapo(d, g, document(), permises(1))['chiffres']


def test_chiffre_entre_crochets_controle(plan):
    d = copy.deepcopy(diapo(plan, 'd1'))
    d['notes'] = 'Un rendement de [87 %].'
    assert '87' in edition.erreurs_diapo(d, diapo(plan, 'd1'), document(), permises(0))['chiffres']


def test_titre_de_partie_controle_les_chiffres():
    assert 'chiffres' in edition.erreurs_partie({'titre': 'Un gain de 73 %', 'accroche': ''}, document())
    assert edition.erreurs_partie({'titre': 'Perdre 40 %', 'accroche': ''}, document()) == {}


def test_legende_trop_longue_retiree(plan):
    origine = diapo(plan, 'd5')
    longue = [{'nom': 'img1.png', 'page': 3, 'legende': 'x' * 80}]
    assert 'legende' not in edition.preparer_diapo(copy.deepcopy(origine), origine, longue)
