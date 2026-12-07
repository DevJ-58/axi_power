"""L'analyse pas à pas, avec un document et une IA fictifs (aucune donnée réelle)."""
import json
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import select

from extraction.modele import Bloc, DocumentExtrait
from moteur import analyse
from moteur.anonymisation import reinjecter
from moteur.ia import QuotaAtteint
from serveur.file_taches import ajouter_tache
from serveur.modeles import Commande, EtatTache, Fichier, Journal, StatutCommande, Tache
from serveur.travailleur import executer_une

APPELS = 4 + 1 + 3 + 1  # résumés (3 parties et la conclusion), plan, 3 parties remplies, notes fixes
PHRASE = 'Le débit du canal a été mesuré chaque matin pendant la saison sèche. '


def document() -> DocumentExtrait:
    blocs, pages = [], []
    for n, titre in enumerate(['Introduction', 'Méthodologie', 'Résultats', 'Conclusion'], start=1):
        texte = (f'Mémoire de Awa Koné. ' if n == 1 else '') + PHRASE * 25
        blocs += [Bloc(len(blocs), 'titre', n, titre, niveau=1), Bloc(len(blocs) + 1, 'paragraphe', n, texte)]
        pages.append(f'{titre} {texte}')
    return DocumentExtrait('docx', 4, blocs, pages)


class IAJuste:
    """Répond juste : une idée à la première page du morceau ; un plan au nombre exact de diapos ;
    des diapos points_cles et des notes au budget demandé."""
    modele = 'simule'
    puce = 'Le débit a été mesuré.'

    def __init__(self, pannes=()):
        self.recus, self.pannes = [], dict(pannes)  # {numéro d'appel: exception}

    def appeler(self, instruction, contenu, schema):
        self.recus.append(contenu)
        if len(self.recus) in self.pannes:
            raise self.pannes.pop(len(self.recus))
        corps = contenu.removeprefix('<document>\n').removesuffix('\n</document>')
        proprietes = schema['properties']
        if 'diapos' in proprietes:  # remplir une partie
            plan = json.loads(corps.split('\n\n', 1)[0])
            n = int(re.search(r'environ (\d+) mots', instruction).group(1))
            rep = {'diapos': [{'forme': 'points_cles', 'titre': f'{d["titre"]} de [ÉTUDIANT-1]', 'notes': mots(n),
                               'contenu': {'puces': [{'titre': 'Mesure', 'texte': self.puce},
                                                     {'titre': 'Saison', 'texte': f'Saison sèche, point {k}.'}]}}
                              for k, d in enumerate(plan['diapos'], start=1)]}
        elif 'couverture' in proprietes:  # notes des diapos fixes
            def budget(role):
                m = re.search(role + r'[^\n]*?environ (\d+) mots', instruction)
                return int(m.group(1)) if m else 0
            e = json.loads(corps)
            rep = {'couverture': mots(budget('couverture')), 'sommaire': mots(budget('sommaire')),
                   'intercalaires': [mots(budget('intercalaires'))] * len(e['parties']) if budget('intercalaires') else [],
                   'conclusion': mots(budget('conclusion'))}
        elif 'parties' in proprietes:
            e = json.loads(corps)
            rep = {'parties': [{'titre': f'Partie de [ÉTUDIANT-1] {p["numero"]}', 'accroche': 'a',
                                'diapos': [{'titre': f'D{k}', 'pages': [p['pages'][0]]} for k in range(1, p['diapos'] + 1)]}
                               for p in e['parties']],
                   'conclusion': {'phrase': 'Fin.', 'bilan': ['b'], 'perspectives': []}}
        else:
            page = int(re.search(r'\[p\. (\d+)\]', corps).group(1))
            rep = {'idees': [{'texte': 'Le débit a été mesuré', 'pages': [page]}], 'chiffres': []}
        return json.dumps(rep), {'lus': 10, 'produits': 5}


def mots(n):
    return ' '.join(['dire'] * n)


@pytest.fixture
def commande(session_test, tmp_path):
    dossier = tmp_path / 'AXI-TEST-ANALYSE'
    dossier.mkdir()
    extrait = dossier / 'extrait.json'
    extrait.write_text(json.dumps(document().vers_dict(), ensure_ascii=False), encoding='utf-8')
    c = Commande(code='AXI-TEST-ANALYSE', statut=StatutCommande.en_analyse,
                 expiration=datetime.now(UTC) + timedelta(days=7), pages=4, prix=3000, type_document='memoire',
                 langue='fr', nb_diapos=8, duree=10, theme='Irriguer juste', template='seve',
                 palette='vert', nom_etudiant='Awa Koné', ecole='INP-HB', encadreur='Dr Yao',
                 whatsapp='+2250700000000', consentement_ia_le=datetime.now(UTC))
    session_test.add(c)
    session_test.flush()
    session_test.add(Fichier(commande_id=c.id, role='extrait', chemin=str(extrait),
                             supprimer_le=datetime.now(UTC) + timedelta(days=7)))
    ajouter_tache(session_test, 'analyser', commande_id=c.id)
    session_test.commit()
    return c


def installer(monkeypatch, ia):
    monkeypatch.setattr(analyse, 'fournisseur', lambda: ia)
    return ia


def jusqu_au_bout(session, maximum=20):
    for _ in range(maximum):
        for t in session.scalars(select(Tache).where(Tache.etat == EtatTache.attente)):
            t.executer_apres = datetime.now(UTC) - timedelta(seconds=1)
        session.commit()
        if not executer_une(session):
            return
    raise AssertionError('analyse sans fin')


def fichier(session, c, role):
    f = session.scalar(select(Fichier).where(Fichier.commande_id == c.id, Fichier.role == role))
    return json.loads(Path(f.chemin).read_text(encoding='utf-8')) if f else None


def en_attente(session, c):
    return session.scalars(select(Tache).where(Tache.commande_id == c.id, Tache.type == 'analyser',
                                               Tache.etat == EtatTache.attente)).all()


def test_une_etape_par_passage(session_test, commande, monkeypatch):
    ia = installer(monkeypatch, IAJuste())
    executer_une(session_test)
    assert len(ia.recus) == 1 and len(fichier(session_test, commande, 'analyse_partiel')['unites']) == 1
    assert len(en_attente(session_test, commande)) == 1
    jusqu_au_bout(session_test)
    assert fichier(session_test, commande, 'analyse') is not None
    assert len(ia.recus) == APPELS
    assert en_attente(session_test, commande) == []


def test_rien_de_personnel_vers_l_ia(session_test, commande, monkeypatch):
    ia = installer(monkeypatch, IAJuste())
    jusqu_au_bout(session_test)
    assert not any('Awa' in r or 'Koné' in r for r in ia.recus)
    notes = session_test.scalars(select(Journal).where(Journal.action == 'ia_appel')).all()
    assert len(notes) == APPELS and {n.detail['commande'] for n in notes} == {commande.id}
    assert 'débit' not in json.dumps([n.detail for n in notes], ensure_ascii=False)


def test_resultat_au_format(session_test, commande, monkeypatch):
    installer(monkeypatch, IAJuste())
    jusqu_au_bout(session_test)
    r = fichier(session_test, commande, 'analyse')
    assert {'version', 'trame', 'langue', 'manquantes', 'ecart', 'parties', 'plan', 'table'} <= set(r)
    assert r['trame'] == 'courte' and r['langue'] == 'fr'
    for partie in r['plan']['parties']:
        assert all(partie['pages'][0] <= p <= partie['pages'][1] for d in partie['diapos'] for p in d['pages'])
    assert sum(len(p['diapos']) for p in r['plan']['parties']) == 8 - 4
    assert reinjecter(r['plan'], r['table'])['parties'][0]['titre'] == 'Partie de Awa Koné 1'
    assert 'Awa' not in json.dumps(r['plan'], ensure_ascii=False)
    session_test.refresh(commande)
    assert commande.statut == StatutCommande.plan_pret


def test_quota_au_milieu(session_test, commande, monkeypatch):
    ia = installer(monkeypatch, IAJuste(pannes={2: QuotaAtteint('quota')}))
    jusqu_au_bout(session_test)
    assert len(ia.recus) == APPELS + 1  # seul l'appel interrompu est refait
    assert ia.recus[1] == ia.recus[2]
    assert fichier(session_test, commande, 'analyse') is not None


def test_reponse_invalide_echec_commande(session_test, commande, monkeypatch):
    class IAFausse(IAJuste):
        def appeler(self, instruction, contenu, schema):
            self.recus.append(contenu)
            return json.dumps({'idees': [{'texte': 'x', 'pages': [99]}], 'chiffres': []}), {}
    ia = installer(monkeypatch, IAFausse())
    jusqu_au_bout(session_test)
    assert len(ia.recus) == 3  # les 3 essais de demander, pas de nouvel essai de la tâche
    session_test.refresh(commande)
    assert commande.statut == StatutCommande.echec and commande.refus == 'analyse'
    (tache,) = session_test.scalars(select(Tache).where(Tache.commande_id == commande.id)).all()
    assert tache.etat == EtatTache.echec


def test_sans_accord(session_test, commande, monkeypatch):
    ia = installer(monkeypatch, IAJuste())
    commande.consentement_ia_le = None
    session_test.commit()
    jusqu_au_bout(session_test)
    assert ia.recus == []
    assert session_test.scalar(select(Journal).where(Journal.action == 'analyse_sans_accord')) is not None
    (tache,) = session_test.scalars(select(Tache).where(Tache.commande_id == commande.id)).all()
    assert tache.etat == EtatTache.faite


def test_trop_pauvre(session_test, commande, monkeypatch, tmp_path):
    ia = installer(monkeypatch, IAJuste())
    vide = DocumentExtrait('docx', 1, [Bloc(0, 'titre', 1, 'Conclusion', niveau=1),
                                       Bloc(1, 'paragraphe', 1, 'Fin.')], ['Conclusion Fin.'])
    f = session_test.scalar(select(Fichier).where(Fichier.role == 'extrait'))
    Path(f.chemin).write_text(json.dumps(vide.vers_dict(), ensure_ascii=False), encoding='utf-8')
    jusqu_au_bout(session_test)
    assert ia.recus == []
    r = fichier(session_test, commande, 'analyse')
    assert r['trop_pauvre'] is True and r['plan'] is None
    session_test.refresh(commande)  # en échec : ne compte plus dans la limite des 2 analyses
    assert commande.statut == StatutCommande.echec and commande.refus == 'trop_pauvre'


def test_pas_de_seconde_chaine_quand_une_analyse_tourne(session_test, fabrique_test, commande, monkeypatch):
    ia = installer(monkeypatch, IAJuste())
    with fabrique_test() as autre:  # une autre chaîne tient la commande (appel IA en cours)
        autre.scalar(select(Commande).where(Commande.id == commande.id).with_for_update())
        executer_une(session_test)
    assert ia.recus == [] and en_attente(session_test, commande) == []


def test_pas_de_doublon_de_tache_suivante(session_test, commande, monkeypatch):
    installer(monkeypatch, IAJuste())
    ajouter_tache(session_test, 'analyser', commande_id=commande.id,
                  executer_apres=datetime.now(UTC) + timedelta(hours=1))  # reprise d'une tâche crue bloquée
    session_test.commit()
    executer_une(session_test)
    assert len(en_attente(session_test, commande)) == 1


def test_partie_titre_seul_pas_resumee_seule(session_test, commande, monkeypatch):
    ia = installer(monkeypatch, IAJuste())
    doc = document()
    doc.blocs.insert(2, Bloc(99, 'titre', 2, 'PARTIE I', niveau=1))
    for i, b in enumerate(doc.blocs):
        b.id = i
    f = session_test.scalar(select(Fichier).where(Fichier.role == 'extrait'))
    Path(f.chemin).write_text(json.dumps(doc.vers_dict(), ensure_ascii=False), encoding='utf-8')
    jusqu_au_bout(session_test)
    resumes = [r for r in ia.recus if '"parties"' not in r]
    assert resumes and all(len(r.split()) > 20 for r in resumes)  # jamais un titre seul envoyé à résumer
    assert fichier(session_test, commande, 'analyse')['plan'] is not None


def test_analyse_complete_jusqu_au_plan_pret(session_test, commande, monkeypatch):
    ia = installer(monkeypatch, IAJuste())
    jusqu_au_bout(session_test)
    assert len(ia.recus) == APPELS
    s = fichier(session_test, commande, 'soutenance')
    assert s['meta']['auteur'] == 'Awa Koné' and s['meta']['titre'] == 'Irriguer juste'
    assert s['parties'][0]['titre'] == 'Partie de Awa Koné 1'
    assert s['parties'][0]['diapos'][0]['titre'] == 'D1 de Awa Koné' and s['parties'][0]['diapos'][0]['notes']
    assert sum(len(p['diapos']) for p in s['parties']) == 4 and s['notes_fixes']['couverture']
    assert 'alertes' in fichier(session_test, commande, 'analyse')
    session_test.refresh(commande)
    assert commande.statut == StatutCommande.plan_pret
    from generateur.construire import charger
    f = session_test.scalar(select(Fichier).where(Fichier.commande_id == commande.id, Fichier.role == 'soutenance'))
    assert charger(f.chemin)['meta']['auteur'] == 'Awa Koné'


def relancer(session, c):
    c.statut = StatutCommande.en_analyse
    ajouter_tache(session, 'analyser', commande_id=c.id)
    session.commit()


def test_empreinte_refait_la_partie(session_test, commande, monkeypatch):
    ia = installer(monkeypatch, IAJuste())
    jusqu_au_bout(session_test)
    f = session_test.scalar(select(Fichier).where(Fichier.commande_id == commande.id, Fichier.role == 'analyse'))
    r = json.loads(Path(f.chemin).read_text(encoding='utf-8'))
    r['plan']['parties'][1]['diapos'][0]['titre'] = 'Titre changé'  # comme le fera l'écran Plan
    Path(f.chemin).write_text(json.dumps(r, ensure_ascii=False), encoding='utf-8')
    relancer(session_test, commande)
    avant = len(ia.recus)
    jusqu_au_bout(session_test)
    nouveaux = ia.recus[avant:]
    # la partie changée, et les notes fixes (elles citent les titres) ; rien d'autre
    assert len(nouveaux) == 2 and 'Titre changé' in nouveaux[0]
    assert fichier(session_test, commande, 'soutenance')['parties'][1]['diapos'][0]['titre'] == 'Titre changé de Awa Koné'


def test_chiffre_douteux_n_echoue_pas(session_test, commande, monkeypatch):
    class IAChiffre(IAJuste):
        puce = 'Le débit atteint 99 litres.'
    ia = installer(monkeypatch, IAChiffre())
    jusqu_au_bout(session_test)
    assert len(ia.recus) == 4 + 1 + 3 * 3 + 1  # chaque partie redemandée 2 fois, acceptée au 3e essai
    s = fichier(session_test, commande, 'soutenance')
    assert all(d['bloquee'] == {'raison': 'chiffre_inconnu', 'nombres': ['99']} for p in s['parties'] for d in p['diapos'])
    alertes = fichier(session_test, commande, 'analyse')['alertes']
    assert [a['type'] for a in alertes].count('chiffre_inconnu') == 4
    session_test.refresh(commande)
    assert commande.statut == StatutCommande.plan_pret


def test_avancement_ecrit(session_test, commande, monkeypatch):
    installer(monkeypatch, IAJuste())
    executer_une(session_test)
    a = fichier(session_test, commande, 'analyse_partiel')['avancement']
    assert a == {'etape': 'resume', 'fait': 1, 'total': 4, 'parties': 3}
    jusqu_au_bout(session_test)
    assert fichier(session_test, commande, 'analyse_partiel')['avancement'] == {
        'etape': 'diapos', 'fait': 4, 'total': 4, 'parties': 3}


def test_ecart_arrete_avant_l_ia(session_test, commande, monkeypatch):
    ia = installer(monkeypatch, IAJuste())
    commande.nb_diapos = 30
    session_test.commit()
    jusqu_au_bout(session_test)
    assert ia.recus == []  # rien n'est dépensé avant le choix de l'étudiant
    r = fichier(session_test, commande, 'analyse')
    assert r['en_attente'] == 'ecart' and r['ecart']['demande'] == 30 and r['ecart']['possible'] < 30


def test_ecart_accepte_va_jusqu_au_plan_pret(session_test, commande, monkeypatch):
    from moteur.analyse import accepter_ecart
    installer(monkeypatch, IAJuste())
    commande.nb_diapos = 30
    session_test.commit()
    jusqu_au_bout(session_test)
    assert accepter_ecart(session_test, commande) is True
    session_test.commit()
    assert accepter_ecart(session_test, commande) is False  # un 2e clic ne relance rien
    assert len(en_attente(session_test, commande)) == 1
    jusqu_au_bout(session_test)
    session_test.refresh(commande)
    assert commande.statut == StatutCommande.plan_pret
    assert fichier(session_test, commande, 'analyse')['ecart']['demande'] == 30


def test_ecriture_reessaie_si_le_fichier_est_lu(monkeypatch, tmp_path):
    # Windows : remplacer un fichier ouvert par la route de suivi échoue un court instant
    import os
    vrai, essais = os.replace, []

    def occupe(a, b):
        essais.append(1)
        if len(essais) < 3:
            raise PermissionError('fichier ouvert')
        vrai(a, b)
    monkeypatch.setattr(analyse.os, 'replace', occupe)
    monkeypatch.setattr(analyse.time, 'sleep', lambda s: None)
    analyse._remplacer(tmp_path / 'a.tmp', tmp_path / 'a.json') if (tmp_path / 'a.tmp').write_text('{}') else None
    assert (tmp_path / 'a.json').read_text() == '{}' and len(essais) == 3


def test_sans_titres(session_test, commande, monkeypatch):
    """Assez de texte mais aucun titre : on le dit à l'étudiant, au lieu de « pas assez de contenu »."""
    ia = installer(monkeypatch, IAJuste())
    plat = DocumentExtrait('docx', 3, [Bloc(k, 'paragraphe', k + 1, PHRASE * 30) for k in range(3)], [PHRASE * 30] * 3)
    f = session_test.scalar(select(Fichier).where(Fichier.role == 'extrait'))
    Path(f.chemin).write_text(json.dumps(plat.vers_dict(), ensure_ascii=False), encoding='utf-8')
    jusqu_au_bout(session_test)
    assert ia.recus == []
    r = fichier(session_test, commande, 'analyse')
    assert r['sans_titres'] is True and r['trop_pauvre'] is False and r['plan'] is None
    session_test.refresh(commande)
    assert commande.statut == StatutCommande.echec and commande.refus == 'sans_titres'
