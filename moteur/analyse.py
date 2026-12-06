"""L'analyse d'une commande, une étape (un seul appel à l'IA) par passage du travailleur.

Ordre : résumé de chaque morceau de chaque partie, puis le plan. Chaque résumé est rangé dans
analyse.partiel.json dès qu'il arrive : un quota atteint ou une panne ne fait refaire que l'appel en
cours. Le résultat final, analyse.json, garde les textes anonymisés et la table qui permettra de
remettre les noms au moment de construire les diapos.
"""
import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from extraction.modele import DocumentExtrait
from extraction.structure import structurer
from moteur.anonymisation import anonymiser_document, connus_de
from moteur.ia import creer_fournisseur, demander
from moteur.plan import SCHEMA_PLAN, assembler, consigne_plan, entree_plan, verifier_plan
from moteur.repartition import MOTS_MIN, repartir
from moteur.resume import CONSIGNE_RESUME, SCHEMA_RESUME, morceaux, verifier_resume
from serveur.modeles import Commande, Fichier, Journal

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
    os.replace(temporaire, chemin)
    if _fichier(session, commande, role) is None:
        session.add(Fichier(commande_id=commande.id, role=role, chemin=str(chemin),
                            supprimer_le=datetime.now(UTC) + CONSERVATION))
        session.flush()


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
    manquants = [n for n in ('type_document', 'langue', 'nb_diapos') if getattr(commande, n) is None]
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
        _ecrire(session, commande, 'analyse', dossier / 'analyse.json',
                {**entete, 'trop_pauvre': True, 'trame': None, 'ecart': None, 'parties': [], 'plan': None,
                 'table': table})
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
    for cle, i, texte in unites:
        if cle in partiel['unites']:
            continue
        partiel['unites'][cle] = demander(ia, CONSIGNE_RESUME, texte, SCHEMA_RESUME,
                                          journal=_noter(session, commande, cle),
                                          verifier=verifier_resume(anonyme, structure.parties[i]))
        _ecrire(session, commande, 'analyse_partiel', dossier / 'analyse.partiel.json', partiel)
        return 'suite'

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
    return 'fini'
