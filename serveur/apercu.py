"""Aperçu (morceau 3c) : le plan validé devient un .pptx, puis des images filigranées.

- « Valider » met en file une tâche « generer » qui porte la version du plan : si le plan change
  entre-temps, la tâche s'arrête sans rien écrire.
- Pendant la fabrication, le plan est fermé (rouvrir, modifier, autre version : 409).
- Une nouvelle version est fabriquée dans un dossier neuf ; l'ancienne n'est effacée qu'après.
- Le .pptx n'est servi par aucune route ici : seules les images filigranées le sont.
"""
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from generateur.construire import TexteTropLongPlan, construire
from generateur.rendu import pptx_en_images
from generateur.texte import polices_trouvees
from moteur import edition
from moteur.analyse import _ecrire, _fichier
from serveur.file_taches import ajouter_tache
from serveur.modeles import Commande, EtatTache, Fichier, Journal, StatutCommande, Tache
from serveur.plan import INTROUVABLE, PlanRefuse, _commande, _json
from serveur.suivi_analyse import commande_active

TYPE = 'generer'
REGENERATIONS_MAX = 2
EN_FABRICATION = 'Ton aperçu est en cours de fabrication.'
TROP_LONG = 'Ce texte est trop long pour tenir sur la diapo : raccourcis-le.'
ECHEC = 'La fabrication a échoué.'
ECHEC_THEME = 'Ton thème est trop long pour la couverture : écris-nous sur WhatsApp.'
PLUS_DE_VERSION = 'Tu as utilisé tes 2 autres versions.'
PAS_PRET = "Ton aperçu n'est pas prêt."
PAS_EN_ECHEC = "Il n'y a rien à réessayer."
ETAPES = ('Construction des diapos', 'Conversion', 'Images')
ACTIVES = (EtatTache.attente, EtatTache.en_cours)


# ───────────── lecture ─────────────

def _derniere_tache(session: Session, commande: Commande) -> Tache | None:
    return session.scalar(select(Tache).where(Tache.commande_id == commande.id, Tache.type == TYPE)
                          .order_by(Tache.id.desc()).limit(1))


def fabrication_en_cours(session: Session, commande: Commande) -> bool:
    t = _derniere_tache(session, commande)
    return t is not None and t.etat in ACTIVES


def _lire(session: Session, commande: Commande, role: str) -> dict | None:
    f = _fichier(session, commande, role)
    if f is None:
        return None
    try:
        return _json(f.chemin)
    except (OSError, ValueError):
        return None


def _images(session: Session, commande: Commande) -> list[Fichier]:
    lignes = session.scalars(select(Fichier).where(Fichier.commande_id == commande.id, Fichier.role == 'apercu',
                                                   Fichier.supprime_le.is_(None))).all()
    return sorted(lignes, key=lambda f: int(Path(f.chemin).stem))


def _etapes(etape: int) -> list[dict]:
    return [{'nom': nom, 'statut': 'fait' if i < etape else 'cours' if i == etape else 'attente'}
            for i, nom in enumerate(ETAPES)]


def etat(session: Session, code: str) -> dict | None:
    c = commande_active(session, code)
    if c is None:
        return None
    partiel = _lire(session, c, 'apercu_partiel') or {}
    tache = _derniere_tache(session, c)
    base = {'code': c.code, 'regenerations': c.regenerations, 'regenerations_max': REGENERATIONS_MAX,
            'etapes': [], 'fait': 0, 'total': 0, 'images': [], 'diapo': None, 'message': None}
    if tache is not None and tache.etat in ACTIVES:
        return {**base, 'etat': 'en_cours', 'etapes': _etapes(int(partiel.get('etape', 0))),
                'fait': int(partiel.get('fait', 0)), 'total': int(partiel.get('total', 0))}
    if partiel.get('etat') == 'plan':
        return {**base, 'etat': 'plan'}  # « Modifier mon plan » : rien n'est validé
    if partiel.get('etat') == 'echec' or (tache is not None and tache.etat == EtatTache.echec):
        # avant « prêt » : une autre version ratée se voit, avec Réessayer (qui ne compte pas)
        return {**base, 'etat': 'echec', 'message': partiel.get('message') or ECHEC}
    if c.statut == StatutCommande.apercu_pret:
        # ?v= : le dossier de la version (v1-p3-t12) ; une nouvelle version change l'adresse, le navigateur recharge
        images = [{'n': int(Path(f.chemin).stem),
                   'url': f'/api/commandes/{c.code}/apercu/{Path(f.chemin).name}?v={Path(f.chemin).parent.parent.name}'}
                  for f in _images(session, c)]
        return {**base, 'etat': 'pret', 'images': images, 'total': len(images)}
    if partiel.get('etat') == 'trop_long':
        return {**base, 'etat': 'trop_long', 'diapo': partiel.get('diapo'), 'message': TROP_LONG}
    return {**base, 'etat': 'plan'}  # rien à montrer : le plan n'est pas validé


def chemin_image(session: Session, code: str, n: int) -> Path:
    c = commande_active(session, code)
    if c is None or c.statut != StatutCommande.apercu_pret:
        raise PlanRefuse(404, INTROUVABLE)
    for f in _images(session, c):
        chemin = Path(f.chemin)
        if chemin.name == f'{n}.jpg' and chemin.is_file():
            return chemin
    raise PlanRefuse(404, INTROUVABLE)


# ───────────── lancer, et les trois boutons de l'écran ─────────────

def _dossier(session: Session, commande: Commande) -> Path:
    return Path(_fichier(session, commande, 'soutenance').chemin).parent


def lancer(session: Session, commande: Commande, version_plan: int) -> None:
    """Met une tâche en file (une seule à la fois) ; l'avancement repart de zéro."""
    if fabrication_en_cours(session, commande):
        return
    _ecrire(session, commande, 'apercu_partiel', _dossier(session, commande) / 'apercu.partiel.json',
            {'etat': 'en_cours', 'etape': 0, 'fait': 0, 'total': 0})
    ajouter_tache(session, TYPE, commande_id=commande.id, donnees={'plan': version_plan})


def _plan_valide(session: Session, commande: Commande) -> dict | None:
    plan = _lire(session, commande, 'plan')
    return plan if plan and plan.get('valide') else None


def autre_version(session: Session, code: str) -> dict:
    c = _commande(session, code)
    if fabrication_en_cours(session, c):
        raise PlanRefuse(409, EN_FABRICATION)
    if c.statut != StatutCommande.apercu_pret or (plan := _plan_valide(session, c)) is None:
        raise PlanRefuse(409, PAS_PRET)
    if c.regenerations >= REGENERATIONS_MAX:
        raise PlanRefuse(409, PLUS_DE_VERSION)
    c.regenerations += 1
    lancer(session, c, plan['version'])
    session.commit()
    return etat(session, code)


def _effacer(session: Session, lignes: list[Fichier]) -> None:
    maintenant = datetime.now(UTC)
    for f in lignes:
        Path(f.chemin).unlink(missing_ok=True)
        f.supprime_le = maintenant


def _sorties(session: Session, commande: Commande) -> list[Fichier]:
    return session.scalars(select(Fichier).where(
        Fichier.commande_id == commande.id, Fichier.role.in_(('pptx', 'apercu', 'finale')),
        Fichier.supprime_le.is_(None))).all()


def modifier(session: Session, code: str) -> dict:
    """« Modifier mon plan » : le plan rouvert, l'aperçu effacé. Revalider ne compte pas une version."""
    from serveur import plan as plan_modifiable
    c = _commande(session, code)
    if fabrication_en_cours(session, c):
        raise PlanRefuse(409, EN_FABRICATION)
    if c.statut not in (StatutCommande.apercu_pret, StatutCommande.plan_pret):
        raise PlanRefuse(409, PAS_PRET)
    c.statut = StatutCommande.plan_pret
    _effacer(session, _sorties(session, c))
    _ecrire(session, c, 'apercu_partiel', _dossier(session, c) / 'apercu.partiel.json', {'etat': 'plan'})
    return plan_modifiable.rouvrir(session, code)


def reessayer(session: Session, code: str) -> dict:
    c = _commande(session, code)
    if fabrication_en_cours(session, c):
        raise PlanRefuse(409, EN_FABRICATION)
    plan = _plan_valide(session, c)
    e = etat(session, code)
    if plan is None or e['etat'] != 'echec':
        raise PlanRefuse(409, PAS_EN_ECHEC)
    lancer(session, c, plan['version'])
    session.commit()
    return etat(session, code)


# ───────────── la tâche du travailleur ─────────────

def _bloquer(plan: dict, ident: str | None) -> str | None:
    """Marque l'élément trop long ; renvoie son nom pour l'écran Plan (« partie:K » compté à partir de 1),
    ou None si ce n'est pas un élément modifiable du plan (couverture, sommaire…)."""
    marque = {'raison': 'trop_long', 'message': TROP_LONG}
    if ident == 'conclusion' and plan.get('conclusion'):
        plan['conclusion']['bloquee'] = marque
        return 'conclusion'
    if ident and ident.startswith('partie:'):
        k = int(ident.split(':')[1])  # le générateur compte les parties à partir de 0
        if 0 <= k < len(plan['parties']):
            plan['parties'][k]['bloquee'] = marque
            return f'partie:{k + 1}'
        return None
    for p in plan['parties']:
        for d in p['diapos']:
            if d['id'] == ident:
                d['bloquee'] = marque
                return ident
    return None


def _verrouiller(session: Session, commande_id: int) -> Commande | None:
    """Verrou bloquant et bref : on attend un autre accès plutôt que d'abandonner la tâche sans rien dire."""
    return session.scalar(select(Commande).where(Commande.id == commande_id).with_for_update())


def generer(session: Session, tache: Tache) -> None:
    c = _verrouiller(session, tache.commande_id)
    if c is None:
        return
    plan_f = _fichier(session, c, 'plan')
    plan = _json(plan_f.chemin) if plan_f else None
    if not plan or not plan.get('valide') or plan.get('version') != tache.donnees.get('plan'):
        return  # le plan a changé depuis : une autre tâche (ou personne) fabriquera
    commande_id, version, plan_chemin = c.id, c.regenerations, Path(plan_f.chemin)
    dossier = _dossier(session, c)
    partiel_chemin = dossier / 'apercu.partiel.json'
    soutenance = _json(_fichier(session, c, 'soutenance').chemin)
    images_doc = Path(_fichier(session, c, 'extrait').chemin).parent / 'images'
    sortie = dossier / 'apercu' / f'v{version}-p{plan["version"]}-t{tache.id}'
    # Verrou relâché pendant LibreOffice (jusqu'à 3 minutes) : le plan reste fermé tant que la tâche tourne.
    session.commit()

    def avancer(etape: int, fait: int = 0, total: int = 0) -> None:
        _ecrire(session, c, 'apercu_partiel', partiel_chemin,
                {'etat': 'en_cours', 'etape': etape, 'fait': fait, 'total': total})

    try:
        sortie.mkdir(parents=True, exist_ok=True)
        finale = sortie / 'finale.json'
        donnees = edition.soutenance_finale(soutenance, plan, images_doc)
        finale.write_text(json.dumps(donnees, ensure_ascii=False), encoding='utf-8')
        pptx = sortie / 'soutenance.pptx'
        avancer(0)
        try:
            rapport = construire(str(finale), str(pptx), version=version)
        except TexteTropLongPlan as e:
            shutil.rmtree(sortie, ignore_errors=True)
            c = _verrouiller(session, commande_id)
            if (element := _bloquer(plan, e.ident)) is not None:
                plan['valide'] = False
                plan['version'] += 1
                _ecrire(session, c, 'plan', plan_chemin, plan)
                _ecrire(session, c, 'apercu_partiel', partiel_chemin, {'etat': 'trop_long', 'diapo': element})
            else:
                _ecrire(session, c, 'apercu_partiel', partiel_chemin,
                        {'etat': 'echec', 'message': ECHEC_THEME if e.ident == 'couverture' else ECHEC})
            c.statut = StatutCommande.plan_pret
            session.add(Journal(niveau='info', action='apercu_trop_long',
                                detail={'commande': commande_id, 'element': e.ident}))
            return
        if not rapport.get('ok', True):
            session.add(Journal(niveau='info', action='apercu_controle', detail={'commande': commande_id}))
        polices = donnees.get('polices') or {}
        absentes = [nom for nom, ok in polices_trouvees(polices.get('titres', 'Syne'),
                                                        polices.get('texte', 'Manrope')).items() if not ok]
        if absentes:  # LibreOffice les remplacera : l'aperçu ne sera pas dans la police du modèle
            session.add(Journal(niveau='erreur', action='polices_absentes',
                                detail={'commande': commande_id, 'polices': absentes}))
        avancer(1)
        images = pptx_en_images(pptx, sortie / 'images', lambda fait, total: avancer(2, fait, total))
    except BaseException:
        shutil.rmtree(sortie, ignore_errors=True)  # rien ne reste sans ligne Fichier (le nettoyage ne le verrait pas)
        raise
    c = _verrouiller(session, commande_id)
    anciennes = _sorties(session, c)
    for role, chemin in [('finale', finale), ('pptx', pptx)] + [('apercu', p) for p in images]:
        session.add(Fichier(commande_id=c.id, role=role, chemin=str(chemin), supprimer_le=c.expiration))
    _effacer(session, anciennes)
    for f in anciennes:  # les dossiers vides de l'ancienne version
        shutil.rmtree(Path(f.chemin).parent if f.role != 'apercu' else Path(f.chemin).parent.parent,
                      ignore_errors=True)
    c.statut = StatutCommande.apercu_pret
    _ecrire(session, c, 'apercu_partiel', partiel_chemin, {'etat': 'pret', 'total': len(images)})
