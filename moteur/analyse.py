"""L'analyse d'une commande, une étape (un seul appel à l'IA) par passage du travailleur.

Ordre : résumé de chaque morceau de chaque partie, puis le plan (analyse.json), puis le contenu de
chaque partie du plan (unités r{k}), puis les notes des diapos fixes, enfin soutenance.json et la
commande passe à plan_pret. Chaque réponse est rangée dans analyse.partiel.json dès qu'elle arrive :
un quota atteint ou une panne ne fait refaire que l'appel en cours. analyse.json garde les textes
anonymisés et la table ; les vrais noms ne sont remis que dans soutenance.json.
"""
import hashlib
import json
import os
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from extraction.modele import DocumentExtrait
from extraction.structure import structurer
from moteur.anonymisation import anonymiser_document, connus_de
from moteur.fixes import SCHEMA_FIXES, consigne_fixes, entree_fixes, fixes_absents, verifier_fixes
from moteur.formes import formes_permises
from moteur.ia import creer_fournisseur, demander
from moteur.notes import budget, mots_pour
from moteur.plan import SCHEMA_PLAN, assembler, consigne_plan, entree_plan, verifier_plan
from moteur.repartition import MOTS_MIN, repartir, sans_titres
from moteur.remplir import (SCHEMA_REMPLIR, consigne_remplir, diapos_finales, entree_remplir, ressources_partie,
                            verifier_remplir)
from moteur.resume import CONSIGNE_RESUME, SCHEMA_RESUME, morceaux, verifier_resume
from moteur.soutenance import alertes, assembler_soutenance
from serveur.file_taches import ajouter_tache
from serveur.modeles import Commande, EtatTache, Fichier, Journal, StatutCommande, Tache

VERSION = 1
CONSERVATION = timedelta(days=7)


def fournisseur():
    from serveur.reglages import charger_reglages
    return creer_fournisseur(charger_reglages())


def _fichier(session: Session, commande: Commande, role: str) -> Fichier | None:
    return session.scalar(select(Fichier).where(Fichier.commande_id == commande.id, Fichier.role == role,
                                                Fichier.supprime_le.is_(None)))


def _ecrire(session: Session, commande: Commande, role: str, chemin: Path, contenu: dict) -> None:
    """Écriture complète puis remplacement : jamais de fichier à moitié écrit."""
    temporaire = chemin.with_suffix('.tmp')
    temporaire.write_text(json.dumps(contenu, ensure_ascii=False), encoding='utf-8')
    _remplacer(temporaire, chemin)
    if _fichier(session, commande, role) is None:
        session.add(Fichier(commande_id=commande.id, role=role, chemin=str(chemin),
                            supprimer_le=datetime.now(UTC) + CONSERVATION))
        session.flush()


def _remplacer(temporaire: Path, chemin: Path, essais: int = 40) -> None:
    """Sous Windows, remplacer un fichier que la route de suivi lit à cet instant échoue : on réessaie."""
    for essai in range(essais):
        try:
            os.replace(temporaire, chemin)
            return
        except PermissionError:
            if essai == essais - 1:
                raise
            time.sleep(0.05)


def _noter(session: Session, commande: Commande, etape: str):
    def journal(note: dict) -> None:
        session.add(Journal(niveau='info', action='ia_appel', detail={**note, 'commande': commande.id, 'etape': etape}))
    return journal


def etape(session: Session, commande: Commande) -> str:
    """Fait une étape. Renvoie 'suite' (il reste du travail), 'fini' ou 'arret' (rien à analyser)."""
    if commande.refus:
        return 'arret'
    if commande.consentement_ia_le is None:  # rien ne part vers l'IA sans l'accord de l'étudiant
        session.add(Journal(niveau='erreur', action='analyse_sans_accord', detail={'commande': commande.id}))
        return 'arret'
    manquants = [n for n in ('type_document', 'langue', 'nb_diapos', 'duree', 'theme', 'palette')
                 if getattr(commande, n) is None]
    if manquants:
        raise ValueError(f"Analyse impossible : {', '.join(manquants)} manquant.")
    extrait = _fichier(session, commande, 'extrait')
    if extrait is None:
        raise ValueError('Analyse impossible : le document n\'a pas été lu.')
    dossier = Path(extrait.chemin).parent
    doc = DocumentExtrait.depuis_dict(json.loads(Path(extrait.chemin).read_text(encoding='utf-8')))
    anonyme, table = anonymiser_document(doc, connus_de(commande))
    structure = structurer(anonyme, commande.type_document)
    rep = repartir(structure, commande.nb_diapos)
    entete = {'version': VERSION, 'langue': commande.langue, 'manquantes': structure.manquantes}
    if rep is None:
        raison = 'sans_titres' if sans_titres(structure) else 'trop_pauvre'
        _ecrire(session, commande, 'analyse', dossier / 'analyse.json',
                {**entete, 'trop_pauvre': raison == 'trop_pauvre', 'sans_titres': raison == 'sans_titres',
                 'trame': None, 'ecart': None, 'parties': [], 'plan': None,
                 'table': table})
        # rien à faire sans inventer : la commande est close et ne compte plus dans la limite des analyses
        commande.statut, commande.refus = StatutCommande.echec, raison
        return 'arret'
    analyse_f = _fichier(session, commande, 'analyse')
    resultat = json.loads(Path(analyse_f.chemin).read_text(encoding='utf-8')) if analyse_f else None
    if rep.ecart and not (resultat or {}).get('ecart_accepte') and not (resultat or {}).get('plan'):
        # document trop court pour le nombre demandé : on attend le choix de l'étudiant, sans dépenser l'IA
        _ecrire(session, commande, 'analyse', dossier / 'analyse.json',
                {**entete, 'en_attente': 'ecart', 'trop_pauvre': False, 'trame': rep.trame, 'ecart': rep.ecart,
                 'parties': [], 'plan': None, 'table': table})
        return 'arret'

    unites = [(f'p{i}m{n}', i, texte)
              for i in [i for p in rep.parties for i in p.indices] + rep.conclusion
              if structure.parties[i].mots >= MOTS_MIN  # un titre seul n'est pas résumé (il garde sa place)
              for n, texte in enumerate(morceaux(anonyme, structure.parties[i]))]
    partiel_f = _fichier(session, commande, 'analyse_partiel')
    partiel = json.loads(Path(partiel_f.chemin).read_text(encoding='utf-8')) if partiel_f else {}
    if partiel.get('version') != VERSION:
        partiel = {'version': VERSION, 'unites': {}}
    ia = fournisseur()

    def avancer(etape_en_cours: str, fait: int, total: int) -> None:
        partiel['avancement'] = {'etape': etape_en_cours, 'fait': fait, 'total': total, 'parties': len(rep.parties)}

    for cle, i, texte in unites:
        if cle in partiel['unites']:
            continue
        partiel['unites'][cle] = demander(ia, CONSIGNE_RESUME, texte, SCHEMA_RESUME,
                                          journal=_noter(session, commande, cle),
                                          verifier=verifier_resume(anonyme, structure.parties[i]))
        avancer('resume', sum(c in partiel['unites'] for c, _, _ in unites), len(unites))
        _ecrire(session, commande, 'analyse_partiel', dossier / 'analyse.partiel.json', partiel)
        return 'suite'

    if not resultat or not resultat.get('plan'):
        resumes = {}
        for cle, i, _ in unites:
            r = resumes.setdefault(i, {'idees': [], 'chiffres': []})
            r['idees'] += partiel['unites'][cle].get('idees', [])
            r['chiffres'] += partiel['unites'][cle].get('chiffres', [])
        plan_ia = demander(ia, consigne_plan(commande.langue),
                           entree_plan(rep, resumes, commande.langue, commande.type_document), SCHEMA_PLAN,
                           journal=_noter(session, commande, 'plan'), verifier=verifier_plan(rep))
        parties = [{'titre_document': structure.parties[i].titre, 'pages': list(structure.parties[i].pages),
                    **resumes.get(i, {'idees': [], 'chiffres': []})} for i in sorted(resumes)]
        _ecrire(session, commande, 'analyse', dossier / 'analyse.json',
                {**entete, 'trop_pauvre': False, 'trame': rep.trame, 'ecart': rep.ecart, 'parties': parties,
                 'plan': assembler(rep, plan_ia), 'table': table})
        avancer('diapos', 0, len(rep.parties) + 1)
        _ecrire(session, commande, 'analyse_partiel', dossier / 'analyse.partiel.json', partiel)
        return 'suite'

    # contenu de chaque partie du plan : un appel par partie, refait si la partie du plan a changé
    plan, mots = resultat['plan'], budget(commande.duree, rep)
    for k, (partie, plan_partie) in enumerate(zip(rep.parties, plan['parties'])):
        cle, empreinte = f'r{k}', _empreinte(plan_partie)
        if (partiel['unites'].get(cle) or {}).get('empreinte') == empreinte:
            continue
        r = ressources_partie(anonyme, structure, partie)
        reponse = demander(ia, consigne_remplir(commande.langue, formes_permises(r), mots, resultat['table']),
                           entree_remplir(anonyme, structure, partie, plan_partie), SCHEMA_REMPLIR,
                           journal=_noter(session, commande, cle),
                           verifier=verifier_remplir(plan_partie, r, anonyme, resultat['table'], mots))
        partiel['unites'][cle] = {'empreinte': empreinte, 'reponse': reponse}
        avancer('diapos', k + 1, len(rep.parties) + 1)
        _ecrire(session, commande, 'analyse_partiel', dossier / 'analyse.partiel.json', partiel)
        return 'suite'

    # notes des diapos fixes (couverture, sommaire, intercalaires, conclusion) : un dernier appel
    complete = rep.trame == 'complete'
    nb_conclusion = (2 if complete else 1) if plan.get('conclusion') else 0
    budgets = {'couverture': mots_pour('couverture', mots), 'sommaire': mots_pour('sommaire', mots),
               'intercalaire': mots_pour('intercalaire', mots) if complete else 0,
               'conclusion': mots_pour('conclusion', mots) * nb_conclusion}
    entree = entree_fixes(plan, commande.langue)
    empreinte = _empreinte({'entree': entree, 'budgets': budgets})
    if (partiel['unites'].get('fixes') or {}).get('empreinte') != empreinte:
        reponse = demander(ia, consigne_fixes(commande.langue, budgets), entree, SCHEMA_FIXES,
                           journal=_noter(session, commande, 'fixes'), verifier=verifier_fixes(plan, anonyme, budgets))
        partiel['unites']['fixes'] = {'empreinte': empreinte, 'reponse': reponse}
        avancer('diapos', len(rep.parties) + 1, len(rep.parties) + 1)
        _ecrire(session, commande, 'analyse_partiel', dossier / 'analyse.partiel.json', partiel)
        return 'suite'

    # assemblage : les vrais noms ne reviennent qu'ici
    images = dossier / 'images'
    remplies = [diapos_finales(partiel['unites'][f'r{k}']['reponse'], plan_partie,
                               ressources_partie(anonyme, structure, partie), anonyme, images)
                for k, (partie, plan_partie) in enumerate(zip(rep.parties, plan['parties']))]
    fixes = partiel['unites']['fixes']['reponse']
    logo = _fichier(session, commande, 'logo')
    soutenance = assembler_soutenance(commande, resultat, remplies, fixes, logo.chemin if logo else None)
    _ecrire(session, commande, 'soutenance', dossier / 'soutenance.json', soutenance)
    resultat['alertes'] = alertes(resultat, remplies, fixes_absents(fixes, anonyme))
    _ecrire(session, commande, 'analyse', dossier / 'analyse.json', resultat)
    commande.statut = StatutCommande.plan_pret
    return 'fini'


def _empreinte(valeur) -> str:
    return hashlib.sha256(json.dumps(valeur, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest()[:16]


def accepter_ecart(session: Session, commande: Commande) -> bool:
    """L'étudiant accepte le nombre de diapos que permet son document : l'analyse reprend.
    False si la commande n'attend pas ce choix (déjà accepté, autre état)."""
    analyse_f = _fichier(session, commande, 'analyse')
    if analyse_f is None or commande.statut != StatutCommande.en_analyse or commande.refus:
        return False
    chemin = Path(analyse_f.chemin)
    resultat = json.loads(chemin.read_text(encoding='utf-8'))
    if resultat.get('en_attente') != 'ecart':
        return False
    resultat.pop('en_attente')
    resultat['ecart_accepte'] = True
    _ecrire(session, commande, 'analyse', chemin, resultat)
    deja = session.scalar(select(Tache.id).where(
        Tache.commande_id == commande.id, Tache.type == 'analyser',
        Tache.etat.in_((EtatTache.attente, EtatTache.en_cours))).limit(1))
    if deja is None:
        ajouter_tache(session, 'analyser', commande_id=commande.id)
    return True


def abandonner_ecart(session: Session, commande: Commande) -> bool:
    """L'étudiant renvoie un document complété : cette commande est close (elle ne compte plus dans la limite)."""
    analyse_f = _fichier(session, commande, 'analyse')
    if analyse_f is None or commande.statut != StatutCommande.en_analyse or commande.refus:
        return False
    resultat = json.loads(Path(analyse_f.chemin).read_text(encoding='utf-8'))
    if resultat.get('en_attente') != 'ecart':
        return False
    commande.statut, commande.refus = StatutCommande.echec, 'abandon'
    return True
