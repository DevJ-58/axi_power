import json
from types import SimpleNamespace

from generateur.construire import charger
from moteur.soutenance import alertes, assembler_soutenance, doublons, titre_court, type_soutenance
from serveur.style import PALETTES


def puces(titre, *textes):
    return {'type': 'points_cles', 'titre': titre, 'notes': 'n', 'source': 'p. 1',
            'puces': [{'titre': 'Point', 'texte': t} for t in textes]}


def test_doublons():
    a = puces('Le canal perd son eau', 'Il fuit au départ.', 'Il fuit à l’arrivée.')
    b = puces('Le canal perd son eau.', 'Il fuit au départ.', 'Il fuit à l’arrivée.')
    c = puces('Les paysans arrosent à la main', 'Deux heures par jour.', 'Le soir surtout.')
    trouves = doublons([[a], [b, c]])
    assert len(trouves) == 1 and trouves[0]['type'] == 'doublon'
    assert trouves[0]['diapo'] == {'partie': 2, 'rang': 1}
    assert doublons([[a, c]]) == []


def test_alertes():
    bloquee = {**puces('T', 'x', 'y'), 'bloquee': {'raison': 'chiffre_inconnu', 'nombres': ['99']}}
    analyse = {'manquantes': ['Discussion'], 'ecart': {'demande': 30, 'possible': 22}}
    types = [a['type'] for a in alertes(analyse, [[bloquee]])]
    assert types == ['chiffre_inconnu', 'manquante', 'ecart']
    assert all(a['message'] for a in alertes(analyse, [[bloquee]]))
    assert alertes({'manquantes': [], 'ecart': None}, [[puces('T', 'x', 'y')]]) == []


def test_titre_court():
    theme = 'Irrigation goutte à goutte des parcelles maraîchères de Bouaké'
    court = titre_court(theme)
    assert len(court) <= 28 and theme.startswith(court) and theme[len(court)] == ' '
    assert titre_court('Irriguer juste') == 'Irriguer juste'


def test_type_soutenance():
    assert type_soutenance('memoire', 'fr') == 'Soutenance de mémoire'
    assert type_soutenance('rapport_stage', 'en') == 'Internship report'


PLAN = {'parties': [{'titre': 'Le terrain de [ÉTUDIANT-1]', 'accroche': 'Une eau comptée.', 'titres_document': [],
                     'pages': [1, 2], 'diapos': []}],
        'conclusion': {'phrase': 'Chaque goutte compte.', 'bilan': ['Le canal fuit.'], 'perspectives': []}}
FIXES = {'couverture': 'Je présente le sujet.', 'sommaire': 'Voici le plan.', 'intercalaires': ['On commence.'],
         'conclusion': 'Pour finir, [ÉTUDIANT-1] retient ceci.'}


def test_assembler_soutenance(tmp_path):
    commande = SimpleNamespace(theme='Irriguer juste', nom_etudiant='Awa Koné', ecole='INP-HB', encadreur='Dr Yao',
                               type_document='memoire', langue='fr', palette='bleu')
    analyse = {'trame': 'complete', 'plan': PLAN, 'table': {'[ÉTUDIANT-1]': 'Awa Koné'}}
    diapos = [[puces('[ÉTUDIANT-1] mesure le débit', 'Le débit baisse.', 'Le canal fuit.')]]
    s = assembler_soutenance(commande, analyse, diapos, FIXES, None)
    assert s['meta']['auteur'] == 'Awa Koné' and s['meta']['type'] == 'Soutenance de mémoire'
    assert s['palette'] == PALETTES['bleu'] and s['polices'] == {'titres': 'Syne', 'texte': 'Manrope'}
    assert s['parties'][0]['titre'] == 'Le terrain de Awa Koné'
    assert s['parties'][0]['diapos'][0]['titre'] == 'Awa Koné mesure le débit'
    assert s['conclusion']['notes'] == 'Pour finir, Awa Koné retient ceci.'
    assert s['notes_fixes'] == {'couverture': 'Je présente le sujet.', 'sommaire': 'Voici le plan.',
                                'intercalaires': ['On commence.']}
    assert '[ÉTUDIANT-1]' not in json.dumps(s, ensure_ascii=False) and 'logo' not in s['meta']
    chemin = tmp_path / 'soutenance.json'
    chemin.write_text(json.dumps(s, ensure_ascii=False), encoding='utf-8')
    assert charger(str(chemin))['meta']['titre'] == 'Irriguer juste'


def test_legende_trop_longue_retiree(tmp_path):
    from moteur.formes import LIMITES
    commande = SimpleNamespace(theme='Irriguer juste', nom_etudiant='Awa Koné', ecole='INP-HB', encadreur='Dr Yao',
                               type_document='memoire', langue='fr', palette='bleu')
    image = {'type': 'texte_image', 'titre': 'T', 'texte': 't', 'image': 'i.png', 'notes': '', 'source': 'p. 1',
             'legende': 'Photo de [ÉTUDIANT-1] ' + 'x' * (LIMITES['legende'] - 25)}
    analyse = {'trame': 'courte', 'plan': PLAN, 'table': {'[ÉTUDIANT-1]': 'Awa Koné Bamba Ouattara Kouassi'}}
    s = assembler_soutenance(commande, analyse, [[image]], FIXES, None)
    assert 'legende' not in s['parties'][0]['diapos'][0]  # « la légende du document, ou aucune »
