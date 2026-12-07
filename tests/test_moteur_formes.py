import json
from pathlib import Path

from extraction.modele import Bloc, DocumentExtrait
from moteur.formes import (LIMITES, colonnes_nombres, diapo_generateur, erreurs_forme, formes_permises,
                           ressources)

TABLEAU = [['Mois', 'Débit', 'Note'], ['Jan', '12,5', 'bon'], ['Fév', '14 %', 'ok']]
# Document fictif.
DOC = DocumentExtrait('docx', 2, [
    Bloc(0, 'titre', 1, 'Résultats', niveau=1),
    Bloc(1, 'paragraphe', 1, "Le débit est de 12,5 l puis 14 l. Pourquoi l'eau manque-t-elle en mars ? On a mesuré."),
    Bloc(2, 'tableau', 2, lignes=TABLEAU),
    Bloc(3, 'image', 2, image='img1.png'),
    Bloc(4, 'legende', 2, 'Figure 1 : le canal principal', lie_a=3),
], ['Résultats Le débit est de 12,5 l puis 14 l.', 'Mois Débit Jan 12,5 Fév 14 %'])
R = ressources(DOC, {0, 1, 2, 3, 4})


def test_ressources_et_formes():
    formes = formes_permises(R)
    assert {'tableau', 'graphique', 'texte_image', 'question', 'chiffres_cles', 'points_cles'} <= set(formes)
    assert 'galerie' not in formes and 'video' not in formes
    assert R.legendes == {3: 'Figure 1 : le canal principal'}
    assert R.questions == ["Pourquoi l'eau manque-t-elle en mars ?"]


def test_formes_minimales():
    doc = DocumentExtrait('docx', 1, [Bloc(0, 'paragraphe', 1, 'Un texte sans nombre ni interrogation.')], [''])
    assert formes_permises(ressources(doc, {0})) == ['points_cles', 'processus', 'cycle', 'avant_apres']


def test_colonnes_nombres():
    assert colonnes_nombres(DOC.blocs[2]) == [1]


def test_tableau_recopie():
    d = diapo_generateur({'forme': 'tableau', 'titre': 'T', 'notes': '', 'contenu': {
        'tableau': 2, 'rangees': [2], 'colonnes': [0, 1]}}, R, Path('/img'))
    assert d == {'type': 'tableau', 'titre': 'T', 'lignes': [['Mois', 'Débit'], ['Fév', '14 %']]}


def test_graphique_valeurs_du_document():
    d = diapo_generateur({'forme': 'graphique', 'titre': 'G', 'notes': '', 'contenu': {
        'tableau': 2, 'categories': 0, 'valeurs': 1, 'rangees': [1, 2], 'forme': 'barres', 'serie': 'Débit'}},
        R, Path('/img'))
    assert d['valeurs'] == [12.5, 14.0] and d['categories'] == ['Jan', 'Fév'] and d['forme'] == 'barres'


def test_image_et_legende_du_document():
    d = diapo_generateur({'forme': 'texte_image', 'titre': 'I', 'notes': '', 'contenu': {'image': 3, 'texte': 'Le canal.'}},
                         R, Path('/dossier/images'))
    assert d['image'] == str(Path('/dossier/images/img1.png')) and d['legende'] == 'Figure 1 : le canal principal'


def puces(n, titre='Puce', texte='Texte court.'):
    return {'forme': 'points_cles', 'titre': 'Titre', 'notes': '',
            'contenu': {'puces': [{'titre': titre, 'texte': texte} for _ in range(n)]}}


def test_erreurs_forme():
    def err(rep):
        return erreurs_forme(rep, R, len)
    assert err(puces(3)) == []
    assert err(puces(6))
    assert err({**puces(3), 'forme': 'galerie'})
    assert err({'forme': 'tableau', 'titre': 'T', 'notes': '', 'contenu': {'tableau': 99, 'rangees': [1], 'colonnes': [0]}})
    assert err({**puces(3), 'titre': 'x' * (LIMITES['titre'] + 1)})
    assert err(puces(3, texte='Appeler le [TÉLÉPHONE].'))
    assert err({'forme': 'question', 'titre': 'Q', 'notes': '', 'contenu': {'texte': "Pourquoi l'eau manque ?", 'sous_texte': 'x'}})
    assert err({'forme': 'question', 'titre': 'Q', 'notes': '',
                'contenu': {'texte': "Pourquoi l'eau manque-t-elle en mars ?", 'sous_texte': 'x'}}) == []
    assert err({'forme': 'graphique', 'titre': 'G', 'notes': '', 'contenu': {
        'tableau': 2, 'categories': 0, 'valeurs': 2, 'rangees': [1, 2], 'forme': 'barres', 'serie': 's'}})  # colonne de texte


def _au_max(champ):
    phrase = 'Débit moyen mesuré au canal principal pendant la saison sèche de chaque année '
    return (f'{champ} ' + phrase * 20)[:LIMITES[champ]].rstrip()  # le nom du champ en tête : l'erreur le dit


def test_limites_tiennent_dans_le_generateur(tmp_path):
    from generateur.construire import charger, construire, planifier
    racine = Path(__file__).resolve().parents[1] / 'exemples'
    data = json.loads((racine / 'soutenance_exemple.json').read_text(encoding='utf-8'))
    for p in data['parties']:
        p['diapos'] = [d for d in p['diapos'] if d['type'] != 'video']
        for d in p['diapos']:
            if d['type'] != 'question':
                d['titre'] = _au_max('titre')
            for v in d.get('valeurs', []) if d['type'] == 'chiffres_cles' else []:
                v['valeur'], v['libelle'] = '12 345,6', _au_max('libelle')
            if d['type'] == 'points_cles':
                d['puces'] = [{'titre': _au_max('puce_titre'), 'texte': _au_max('puce_texte')}
                              for _ in d['puces'][:5]]
            if d['type'] == 'processus':
                for x in d['etapes']:
                    x['titre'], x['texte'] = _au_max('etape_titre'), _au_max('etape_texte')
            if d['type'] == 'cycle':
                d['etapes'] = [_au_max('cycle_etape')] * len(d['etapes'])
            if d['type'] == 'avant_apres':
                for c in ('avant', 'apres'):
                    d[c]['titre'] = _au_max('ba_titre')
                    d[c]['points'] = [_au_max('ba_point')] * len(d[c]['points'])
            if d['type'] == 'question':
                d['texte'], d['sous_texte'] = _au_max('question'), _au_max('sous_texte')
            if d['type'] == 'texte_image':
                d['texte'], d['legende'] = _au_max('texte_image'), _au_max('legende')
            if d['type'] == 'tableau':
                d['lignes'] = [[_au_max('cellule')] * 5 for _ in range(6)]
            if d['type'] == 'graphique':
                d['serie'] = _au_max('serie')
            for im in d.get('images', []) if d['type'] == 'galerie' else []:
                im['legende'] = _au_max('legende')
    chemin = tmp_path / 'limites.json'
    for p in data['parties']:  # chemins des médias relatifs au dossier de l'exemple
        for d in p['diapos']:
            if d.get('image'):
                d['image'] = str(racine / d['image'])
            for im in d.get('images', []):
                im['image'] = str(racine / im['image'])
    chemin.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
    attendu = len(planifier(charger(str(chemin))))
    rapport = construire(str(chemin), str(tmp_path / 'limites.pptx'))
    assert rapport['n'] == attendu  # aucune diapo coupée en deux, aucun texte refusé


def test_champ_manquant_refuse():
    # sans « texte », diapo_generateur planterait plus tard : la réponse doit être redemandée
    assert erreurs_forme({'forme': 'points_cles', 'titre': 'T', 'notes': '',
                          'contenu': {'puces': [{'titre': 'a'}, {'titre': 'b', 'texte': 'x'}]}}, R, len)
    assert erreurs_forme({'forme': 'texte_image', 'titre': 'T', 'notes': '', 'contenu': {'image': 3}}, R, len)
    assert erreurs_forme({'forme': 'avant_apres', 'titre': 'T', 'notes': '', 'contenu': {
        'avant': {'points': ['a', 'b']}, 'apres': {'titre': 'x', 'points': ['a', 'b']}}}, R, len)


def test_contenu_mal_forme_refuse_sans_planter():
    for contenu in ({'puces': ['a', 'b']}, {'avant': ['a'], 'apres': ['b']}, {'image': [3], 'texte': 't'},
                    {'images': [[3], [3]]}, {'tableau': 2, 'categories': 0, 'valeurs': 1, 'rangees': [1, 2],
                                             'forme': 'barres', 'chiffre': '45 %'}):
        for forme in ('points_cles', 'avant_apres', 'texte_image', 'galerie', 'graphique'):
            erreurs_forme({'forme': forme, 'titre': 'T', 'notes': '', 'contenu': contenu}, R, len)  # ne plante pas
    assert erreurs_forme({'forme': 'points_cles', 'titre': 'T', 'notes': '', 'contenu': {'puces': ['a', 'b']}}, R, len)
    assert erreurs_forme({'forme': 'graphique', 'titre': 'T', 'notes': '', 'contenu': {
        'tableau': 2, 'categories': 0, 'valeurs': 1, 'rangees': [1, 2], 'forme': 'barres', 'chiffre': '45 %'}}, R, len)


def test_milliers_ambigus_pas_de_graphique():
    t = Bloc(9, 'tableau', 1, lignes=[['Année', 'Ventes'], ['2020', '1.250'], ['2021', '1.300']])
    assert colonnes_nombres(t) == [0]  # « 1.250 » : mille deux cent cinquante ou 1,25 ? pas de graphique
    t = Bloc(9, 'tableau', 1, lignes=[['Année', 'Ventes'], ['2020', '1 250'], ['2021', '12,5']])
    assert colonnes_nombres(t) == [0, 1]


def test_cellule_et_categorie_mesurees_avec_les_vrais_noms():
    t = Bloc(2, 'tableau', 2, lignes=[['Client', 'Débit'], ['[ENTREPRISE-1]', '12']])
    r = ressources(DocumentExtrait('docx', 2, [t], ['', '']), {2})
    long = {'[ENTREPRISE-1]': 'Société Ivoirienne de Raffinage et Distribution'}
    def mesure(x):
        return len(x.replace('[ENTREPRISE-1]', long['[ENTREPRISE-1]']))
    assert erreurs_forme({'forme': 'tableau', 'titre': 'T', 'notes': '',
                          'contenu': {'tableau': 2, 'rangees': [1], 'colonnes': [0, 1]}}, r, mesure)
    assert erreurs_forme({'forme': 'graphique', 'titre': 'T', 'notes': '', 'contenu': {
        'tableau': 2, 'categories': 0, 'valeurs': 1, 'rangees': [1], 'forme': 'barres'}}, r, mesure)
    assert erreurs_forme({'forme': 'graphique', 'titre': 'T', 'notes': '', 'contenu': {
        'tableau': 2, 'categories': 0, 'valeurs': 1, 'rangees': [1], 'forme': 'barres'}}, r, len) == []


def test_graphique_sans_forme_refuse_sans_planter():
    assert erreurs_forme({'forme': 'graphique', 'titre': 'G', 'notes': '', 'contenu': {
        'tableau': 2, 'categories': 0, 'valeurs': 1, 'rangees': [1, 2]}}, R, len)
