"""Le plan modifiable d'une commande (écran Plan) : lecture, écritures versionnées, images.

Chaque écriture tient la commande sous verrou, vérifie la version envoyée (deux onglets ouverts ne
s'écrasent pas) et refait les contrôles de `moteur/edition.py`. La réponse ne contient jamais de
chemin de fichier : les images sont désignées par leur nom.
"""
import copy
import json
import re
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from extraction.modele import DocumentExtrait
from moteur import edition
from moteur.analyse import _ecrire, _fichier
from moteur.remplir import source
from serveur.modeles import Commande, StatutCommande
from serveur.suivi_analyse import commande_active

INTROUVABLE = 'Commande introuvable.'
PAS_PRET = "Ton plan n'est pas encore prêt."
VERSION = 'Ton plan a changé ailleurs. Recharge la page.'
VALIDE = 'Ton plan est validé. Rouvre-le pour le modifier.'
DERNIERE = 'Une partie garde au moins une diapo.'
BLOQUEES = 'Corrige ou supprime les diapos en rouge avant de valider.'
DIAPO_INTROUVABLE = 'Diapo introuvable.'
PARTIE_INTROUVABLE = 'Partie introuvable.'
NOM_IMAGE = re.compile(r'^[\w-]+(\.[\w-]+)*$')


class PlanRefuse(Exception):
    def __init__(self, statut: int, message: str | None = None, erreurs: dict | None = None):
        self.statut, self.message, self.erreurs = statut, message, erreurs
        super().__init__(message or str(erreurs))

    def corps(self) -> dict:
        return {'erreurs': self.erreurs} if self.erreurs is not None else {'message': self.message}


@dataclass
class Contexte:
    commande: Commande
    dossier: Path
    soutenance: dict
    analyse: dict
    doc: DocumentExtrait
    plan: dict

    def origines(self) -> dict[str, dict]:
        depart = edition.plan_depuis(self.soutenance, self.analyse)
        return {d['id']: d for p in depart['parties'] for d in p['diapos']}

    def permises(self, k: int) -> list[dict]:
        origines = self.origines()
        deja = []
        for d in self.plan['parties'][k]['diapos']:
            o = origines.get(d['id']) or {}
            deja += [o['image']] if o.get('image') else []
            deja += [i['image'] for i in o.get('images') or []]
        return edition.images_permises(self.doc, self.plan['parties'][k].get('pages') or [], deja)


def _json(chemin: str) -> dict:
    return json.loads(Path(chemin).read_text(encoding='utf-8'))


def _commande(session: Session, code: str) -> Commande:
    c = session.scalar(select(Commande).where(Commande.code == code).with_for_update())
    if c is None or commande_active(session, code) is None:
        raise PlanRefuse(404, INTROUVABLE)
    return c


def contexte(session: Session, code: str) -> Contexte:
    """La commande sous verrou et son plan ; crée plan.json à la première lecture."""
    c = _commande(session, code)
    if c.statut != StatutCommande.plan_pret:
        raise PlanRefuse(409, PAS_PRET)
    fichiers = {role: _fichier(session, c, role) for role in ('soutenance', 'analyse', 'extrait', 'plan')}
    if not all(fichiers[r] for r in ('soutenance', 'analyse', 'extrait')):
        raise PlanRefuse(409, PAS_PRET)
    soutenance, analyse = _json(fichiers['soutenance'].chemin), _json(fichiers['analyse'].chemin)
    doc = DocumentExtrait.depuis_dict(_json(fichiers['extrait'].chemin))
    dossier = Path(fichiers['soutenance'].chemin).parent
    ctx = Contexte(c, dossier, soutenance, analyse, doc, None)
    if fichiers['plan'] is None:
        ctx.plan = edition.plan_depuis(soutenance, analyse)
        _ecrire(session, c, 'plan', dossier / 'plan.json', ctx.plan)  # validé avec le reste : le verrou tient
    else:
        ctx.plan = _json(fichiers['plan'].chemin)
    return ctx


def vue(ctx: Contexte) -> dict:
    parties = []
    for k, p in enumerate(ctx.plan['parties']):
        diapos = [{**copy.deepcopy(d), 'source': source(d.get('pages') or [])} for d in p['diapos']]
        parties.append({'titre': p['titre'], 'accroche': p.get('accroche', ''), 'diapos': diapos,
                        'images': ctx.permises(k), **({'bloquee': p['bloquee']} if p.get('bloquee') else {})})
    return {'version': ctx.plan['version'], 'valide': ctx.plan['valide'], 'parties': parties,
            'conclusion': ctx.plan.get('conclusion') or {}, 'notes_fixes': ctx.plan.get('notes_fixes') or {},
            'fixes': {'couverture': (ctx.soutenance.get('meta') or {}).get('titre', ''),
                      'conclusion': bool(ctx.plan.get('conclusion'))},
            'alertes': edition.alertes_plan(ctx.plan, ctx.analyse),
            'nb_diapos': sum(len(p['diapos']) for p in ctx.plan['parties'])}


def lire(session: Session, code: str) -> dict:
    reponse = vue(contexte(session, code))
    session.commit()
    return reponse


def _version(corps) -> int:
    v = corps.get('version') if isinstance(corps, dict) else None
    if not isinstance(v, int) or isinstance(v, bool):
        raise PlanRefuse(422, erreurs={'version': 'Version manquante.'})
    return v


def _ouvert(ctx: Contexte, version: int) -> None:
    if ctx.plan['valide']:
        raise PlanRefuse(409, VALIDE)
    if version != ctx.plan['version']:
        raise PlanRefuse(409, VERSION)


def _enregistrer(session: Session, ctx: Contexte) -> dict:
    ctx.plan['version'] += 1
    _ecrire(session, ctx.commande, 'plan', ctx.dossier / 'plan.json', ctx.plan)
    session.commit()
    return vue(ctx)


def _trouver(ctx: Contexte, ident: str) -> tuple[int, int]:
    for k, p in enumerate(ctx.plan['parties']):
        for j, d in enumerate(p['diapos']):
            if d['id'] == ident:
                return k, j
    raise PlanRefuse(404, DIAPO_INTROUVABLE)


def ecrire(session: Session, code: str, corps, action) -> dict:
    """Le cadre commun : contexte sous verrou, version, action, enregistrement."""
    version = _version(corps)
    ctx = contexte(session, code)
    _fermer_si_fabrication(session, ctx.commande)
    _ouvert(ctx, version)
    action(ctx)
    if action is valider:  # le plan validé part à la fabrication de l'aperçu
        from serveur.apercu import lancer
        lancer(session, ctx.commande, ctx.plan['version'] + 1)  # la version que _enregistrer va écrire
    return _enregistrer(session, ctx)


def _fermer_si_fabrication(session: Session, commande: Commande) -> None:
    from serveur.apercu import EN_FABRICATION, fabrication_en_cours
    if fabrication_en_cours(session, commande):
        raise PlanRefuse(409, EN_FABRICATION)


def modifier_diapo(ident: str, corps):
    def action(ctx: Contexte):
        k, j = _trouver(ctx, ident)
        origine = ctx.origines()[ident]
        envoyee = corps.get('diapo')
        if not isinstance(envoyee, dict):
            raise PlanRefuse(422, erreurs={'diapo': 'Diapo mal formée.'})
        permises = ctx.permises(k)
        erreurs = edition.erreurs_diapo({**envoyee, 'id': ident}, origine, ctx.doc, permises)
        if erreurs:
            raise PlanRefuse(422, erreurs=erreurs)
        ctx.plan['parties'][k]['diapos'][j] = edition.preparer_diapo(envoyee, origine, permises)
    return action


def supprimer_diapo(ident: str):
    def action(ctx: Contexte):
        k, j = _trouver(ctx, ident)
        if len(ctx.plan['parties'][k]['diapos']) <= 1:
            raise PlanRefuse(409, DERNIERE)
        del ctx.plan['parties'][k]['diapos'][j]
    return action


def ordonner(corps):
    def action(ctx: Contexte):
        voulu = corps.get('parties')
        actuel = [[d['id'] for d in p['diapos']] for p in ctx.plan['parties']]
        if not (isinstance(voulu, list) and len(voulu) == len(actuel) and all(
                isinstance(ids, list) and len(ids) == len(set(map(str, ids))) and sorted(map(str, ids)) == sorted(a)
                for ids, a in zip(voulu, actuel))):
            raise PlanRefuse(422, erreurs={'ordre': 'Chaque diapo reste dans sa partie : seul l’ordre change.'})
        for p, ids in zip(ctx.plan['parties'], voulu):
            par_id = {d['id']: d for d in p['diapos']}
            p['diapos'] = [par_id[i] for i in ids]
    return action


def modifier_partie(k: int, corps):
    def action(ctx: Contexte):
        if not 1 <= k <= len(ctx.plan['parties']):
            raise PlanRefuse(404, PARTIE_INTROUVABLE)
        champs = {'titre': corps.get('titre'), 'accroche': corps.get('accroche') or ''}
        erreurs = edition.erreurs_partie(champs, ctx.doc)
        if erreurs:
            raise PlanRefuse(422, erreurs=erreurs)
        ctx.plan['parties'][k - 1].update(champs)
        ctx.plan['parties'][k - 1].pop('bloquee', None)  # réécrite : à revérifier par la fabrication
    return action


def modifier_conclusion(corps):
    def action(ctx: Contexte):
        conclusion = corps.get('conclusion')
        erreurs = edition.erreurs_conclusion(conclusion, ctx.doc) if isinstance(conclusion, dict) else {
            'conclusion': 'Conclusion mal formée.'}
        if erreurs:
            raise PlanRefuse(422, erreurs=erreurs)
        ctx.plan['conclusion'] = {k: conclusion.get(k) for k in ('phrase', 'bilan', 'perspectives', 'notes')
                                  if conclusion.get(k) is not None}
    return action


def modifier_notes_fixes(corps):
    def action(ctx: Contexte):
        notes = corps.get('notes_fixes')
        erreurs = edition.erreurs_notes_fixes(notes, ctx.doc, len(ctx.plan['parties'])) if isinstance(
            notes, dict) else {'notes_fixes': 'Notes mal formées.'}
        if erreurs:
            raise PlanRefuse(422, erreurs=erreurs)
        ctx.plan['notes_fixes'] = {'couverture': notes.get('couverture') or '', 'sommaire': notes.get('sommaire') or '',
                                   'intercalaires': list(notes.get('intercalaires') or [])}
    return action


def revenir(ctx: Contexte) -> None:
    version = ctx.plan['version']
    ctx.plan = edition.plan_depuis(ctx.soutenance, ctx.analyse)
    ctx.plan['version'] = version


def valider(ctx: Contexte) -> None:
    if (any(d.get('bloquee') for p in ctx.plan['parties'] for d in p['diapos'])
            or any(p.get('bloquee') for p in ctx.plan['parties']) or (ctx.plan.get('conclusion') or {}).get('bloquee')):
        raise PlanRefuse(409, BLOQUEES)
    ctx.plan['valide'] = True


def rouvrir(session: Session, code: str) -> dict:
    ctx = contexte(session, code)
    _fermer_si_fabrication(session, ctx.commande)
    ctx.plan['valide'] = False
    return _enregistrer(session, ctx)


def chemin_image(session: Session, code: str, nom: str) -> Path:
    c = commande_active(session, code)
    if c is None or not NOM_IMAGE.match(nom):
        raise PlanRefuse(404, INTROUVABLE)
    extrait = _fichier(session, c, 'extrait')
    if extrait is None:
        raise PlanRefuse(404, INTROUVABLE)
    dossier = (Path(extrait.chemin).parent / 'images').resolve()
    chemin = (dossier / nom).resolve()
    if chemin.parent != dossier or not chemin.is_file():
        raise PlanRefuse(404, INTROUVABLE)
    return chemin
