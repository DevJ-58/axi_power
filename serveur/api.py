"""L'API d'axi_power. Lancer : python -m uvicorn serveur.api:creer_app --factory --reload"""
import math
from collections.abc import Iterator
from pathlib import Path

import re

from fastapi import Depends, FastAPI, File, Form, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
from sqlalchemy import select, text
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from extraction.refus import FichierRefuse
from extraction.verifier import TAILLE_MAX
from serveur.envois import MIO, effacer_envoi, enregistrer_envoi, etat_envoi
from serveur.informations import (LOGO_MAX, MESSAGES_CHAMPS, CommandeFermee, LogoRefuse, a_un_logo,
                                  enregistrer_informations, preparer_logo, verifier_informations,
                                  verifier_ouverte)
from serveur.modeles import Commande, Journal, Tarif
from serveur import apercu
from serveur import plan as plan_modifiable
from serveur.suivi import MESSAGE_INTROUVABLE, retrouver
from serveur.suivi_analyse import commande_active, etat_analyse
from serveur.style import InfosManquantes, enregistrer_style, verifier_prete_pour_style, verifier_style

MARGE_MULTIPART = 64 * 1024  # en-têtes du formulaire autour du fichier
ROUTE_INFOS = re.compile(r'^/api/commandes/[^/]+/informations$')
INTROUVABLE = {'message': 'Commande introuvable.'}
RIEN_A_CHOISIR = "Rien à choisir : ton analyse suit son cours."
SANS_TAILLE = "Envoi refusé : sa taille doit être annoncée. Réessaie depuis le site."


class TarifSortie(BaseModel):
    pages_min: int
    pages_max: int
    prix: int


def _session(request: Request) -> Iterator[Session]:
    with request.app.state.fabrique() as session:
        yield session


def _longueur(request: Request) -> int:
    try:
        return int(request.headers.get('content-length', '0'))
    except ValueError:
        return 0


async def _corps_json(request: Request) -> object:
    """Le corps JSON lu à part : un corps illisible devient None, refusé ensuite champ par champ."""
    try:
        return await request.json()
    except ValueError:
        return None


def _refus(e: FichierRefuse) -> JSONResponse:
    return JSONResponse({'raison': e.raison, 'message': e.message}, status_code=413 if e.raison == 'taille' else 422)


def creer_app(fabrique: sessionmaker | None = None, dossier: Path | None = None) -> FastAPI:
    if fabrique is None or dossier is None:
        from serveur.reglages import charger_reglages
        reglages = charger_reglages()
        if fabrique is None:
            from serveur.base import creer_moteur, fabrique_sessions
            fabrique = fabrique_sessions(creer_moteur(reglages.database_url))
        if dossier is None:
            dossier = reglages.dossier_donnees

    app = FastAPI(title='axi_power', version='0.1.0')
    app.state.fabrique = fabrique
    app.state.dossier = Path(dossier).resolve()

    @app.middleware('http')
    async def taille_annoncee(request: Request, suite):
        """Un envoi annoncé trop gros est refusé avant d'être reçu : il ne remplit ni le disque ni la mémoire."""
        envoi = (request.method == 'POST' and request.url.path == '/api/commandes') or             (request.method == 'PUT' and ROUTE_INFOS.match(request.url.path))
        if envoi and ('content-length' not in request.headers or 'transfer-encoding' in request.headers):
            # sans taille annoncée, l'envoi serait reçu en entier avant tout refus ; un navigateur l'annonce toujours
            return JSONResponse({'message': SANS_TAILLE}, status_code=411)
        if request.method == 'POST' and request.url.path == '/api/commandes':
            try:
                longueur = int(request.headers.get('content-length', '0'))
            except ValueError:
                longueur = 0
            if longueur > TAILLE_MAX + MARGE_MULTIPART:
                return _refus(FichierRefuse('taille', mo=math.ceil(longueur / MIO)))
        if request.method == 'PUT' and ROUTE_INFOS.match(request.url.path):
            if _longueur(request) > LOGO_MAX + MARGE_MULTIPART:
                return JSONResponse({'erreurs': {'logo': MESSAGES_CHAMPS['logo']}}, status_code=413)
        return await suite(request)

    @app.get('/api/sante')
    def sante(session: Session = Depends(_session)):
        try:
            session.execute(text('SELECT 1'))
        except SQLAlchemyError:
            return JSONResponse({'etat': 'degrade', 'base': 'injoignable'}, status_code=503)
        return {'etat': 'ok', 'base': 'ok'}

    @app.get('/api/tarifs', response_model=list[TarifSortie])
    def tarifs(session: Session = Depends(_session)):
        return session.scalars(select(Tarif).order_by(Tarif.pages_min)).all()

    @app.post('/api/commandes', status_code=201)
    def creer_commande(request: Request, fichier: UploadFile = File(...), session: Session = Depends(_session)):
        try:
            longueur = int(request.headers.get('content-length', '0'))
        except ValueError:
            longueur = 0
        try:
            commande = enregistrer_envoi(session, request.app.state.dossier, fichier.filename, fichier.file,
                                         taille_annoncee=longueur or None)
        except FichierRefuse as e:
            session.rollback()
            return _refus(e)
        try:
            session.commit()
        except BaseException:
            session.rollback()
            effacer_envoi(request.app.state.dossier, commande.code)
            raise
        return {'code': commande.code}

    @app.put('/api/commandes/{code}/informations')
    def informations(code: str, request: Request,
                     whatsapp: str | None = Form(None), type_document: str | None = Form(None),
                     theme: str | None = Form(None), duree: str | None = Form(None),
                     langue: str | None = Form(None), nom_etudiant: str | None = Form(None),
                     ecole: str | None = Form(None), encadreur: str | None = Form(None),
                     retirer_logo: bool = Form(False), logo: UploadFile | None = File(None),
                     session: Session = Depends(_session)):
        # verrou sur la commande jusqu'au commit : deux envois simultanés passent l'un après l'autre
        commande = session.scalar(select(Commande).where(Commande.code == code).with_for_update())
        if commande is None:
            return JSONResponse(INTROUVABLE, status_code=404)
        propres, erreurs = verifier_informations({
            'whatsapp': whatsapp, 'type_document': type_document, 'theme': theme, 'duree': duree,
            'langue': langue, 'nom_etudiant': nom_etudiant, 'ecole': ecole, 'encadreur': encadreur})
        image = None
        if logo is not None and logo.filename:
            try:
                image = preparer_logo(logo.file.read(LOGO_MAX + 1))
            except LogoRefuse:
                erreurs['logo'] = MESSAGES_CHAMPS['logo']
        try:
            if erreurs:  # la commande fermée passe avant les erreurs de champs
                verifier_ouverte(commande)
                return JSONResponse({'erreurs': erreurs}, status_code=422)
            finition = enregistrer_informations(session, request.app.state.dossier, commande, propres,
                                                image, retirer_logo)
        except CommandeFermee as e:
            session.rollback()
            return JSONResponse({'message': e.message}, status_code=409)
        try:
            session.commit()
        except BaseException:
            session.rollback()
            finition.annuler()
            raise
        try:
            finition.valider()
        except OSError as e:  # les informations sont enregistrées ; le logo reste l'ancien, on le note
            finition.annuler()
            session.add(Journal(niveau='erreur', action='logo_non_range', detail={'code': code, 'erreur': str(e)}))
            session.commit()
        return {'enregistre': True, 'logo': a_un_logo(session, commande)}

    @app.put('/api/commandes/{code}/style')
    def style(code: str, corps: object = Depends(_corps_json), session: Session = Depends(_session)):
        commande = session.scalar(select(Commande).where(Commande.code == code).with_for_update())
        if commande is None:
            return JSONResponse(INTROUVABLE, status_code=404)
        propres, erreurs = verifier_style(corps)
        try:
            if erreurs:  # comme à l'écran 2 : une commande fermée passe avant les erreurs de champs
                verifier_prete_pour_style(commande)
                return JSONResponse({'erreurs': erreurs}, status_code=422)
            enregistrer_style(session, commande, propres)
        except (CommandeFermee, InfosManquantes) as e:
            session.rollback()
            return JSONResponse({'message': e.message}, status_code=409)
        session.commit()
        return {'enregistre': True}

    @app.post('/api/suivi')
    def suivi(corps: object = Depends(_corps_json), session: Session = Depends(_session)):
        trouve = retrouver(session, corps)
        if trouve is None:
            return JSONResponse({'message': MESSAGE_INTROUVABLE}, status_code=404)
        return trouve

    @app.get('/api/commandes/{code}/envoi')
    def envoi(code: str, session: Session = Depends(_session)):
        etat = etat_envoi(session, code)
        if etat is None:
            return JSONResponse(INTROUVABLE, status_code=404)
        return etat

    @app.get('/api/commandes/{code}/analyse')
    def suivi_analyse(code: str, session: Session = Depends(_session)):
        etat = etat_analyse(session, code)
        if etat is None:
            return JSONResponse(INTROUVABLE, status_code=404)
        return etat

    def choix_ecart(code: str, session: Session, action) -> JSONResponse | None:
        commande = commande_active(session, code)
        if commande is None:
            return JSONResponse(INTROUVABLE, status_code=404)
        try:  # deux clics : un seul passe ; le travailleur tient la commande : on n'attend pas son appel à l'IA
            session.refresh(commande, with_for_update={'nowait': True})
        except OperationalError:
            session.rollback()
            return JSONResponse({'message': RIEN_A_CHOISIR}, status_code=409)
        if not action(session, commande):
            session.rollback()
            return JSONResponse({'message': RIEN_A_CHOISIR}, status_code=409)
        session.commit()
        return None

    @app.post('/api/commandes/{code}/analyse/continuer')
    def continuer_analyse(code: str, session: Session = Depends(_session)):
        from moteur.analyse import accepter_ecart
        return choix_ecart(code, session, accepter_ecart) or {'continue': True}

    @app.post('/api/commandes/{code}/analyse/abandonner')
    def abandonner_analyse(code: str, session: Session = Depends(_session)):
        from moteur.analyse import abandonner_ecart
        return choix_ecart(code, session, abandonner_ecart) or {'abandonne': True}

    def _plan(session: Session, faire) -> JSONResponse | dict:
        try:
            return faire()
        except plan_modifiable.PlanRefuse as e:
            session.rollback()
            return JSONResponse(e.corps(), status_code=e.statut)

    def _ecrire_plan(code: str, session: Session, corps, action) -> JSONResponse | dict:
        return _plan(session, lambda: plan_modifiable.ecrire(session, code, corps, action))

    @app.get('/api/formes')
    def formes():
        from moteur.edition import COMMUNS, FORMES, LIMITES_PLAN
        from moteur.formes import LIMITES
        return {'formes': FORMES, 'communs': COMMUNS, 'limites': {**LIMITES, **LIMITES_PLAN}}

    @app.get('/api/commandes/{code}/plan')
    def lire_plan(code: str, session: Session = Depends(_session)):
        return _plan(session, lambda: plan_modifiable.lire(session, code))

    @app.put('/api/commandes/{code}/plan/diapos/{ident}')
    def modifier_diapo(code: str, ident: str, corps: object = Depends(_corps_json),
                       session: Session = Depends(_session)):
        return _ecrire_plan(code, session, corps, plan_modifiable.modifier_diapo(ident, corps or {}))

    @app.delete('/api/commandes/{code}/plan/diapos/{ident}')
    def supprimer_diapo(code: str, ident: str, version: int | None = None, session: Session = Depends(_session)):
        return _ecrire_plan(code, session, {'version': version}, plan_modifiable.supprimer_diapo(ident))

    @app.put('/api/commandes/{code}/plan/ordre')
    def ordonner_plan(code: str, corps: object = Depends(_corps_json), session: Session = Depends(_session)):
        return _ecrire_plan(code, session, corps, plan_modifiable.ordonner(corps or {}))

    @app.put('/api/commandes/{code}/plan/parties/{k}')
    def modifier_partie(code: str, k: int, corps: object = Depends(_corps_json),
                        session: Session = Depends(_session)):
        return _ecrire_plan(code, session, corps, plan_modifiable.modifier_partie(k, corps or {}))

    @app.put('/api/commandes/{code}/plan/conclusion')
    def modifier_conclusion(code: str, corps: object = Depends(_corps_json), session: Session = Depends(_session)):
        return _ecrire_plan(code, session, corps, plan_modifiable.modifier_conclusion(corps or {}))

    @app.put('/api/commandes/{code}/plan/notes-fixes')
    def modifier_notes_fixes(code: str, corps: object = Depends(_corps_json), session: Session = Depends(_session)):
        return _ecrire_plan(code, session, corps, plan_modifiable.modifier_notes_fixes(corps or {}))

    @app.post('/api/commandes/{code}/plan/revenir')
    def revenir_plan(code: str, corps: object = Depends(_corps_json), session: Session = Depends(_session)):
        return _ecrire_plan(code, session, corps, plan_modifiable.revenir)

    @app.post('/api/commandes/{code}/plan/valider')
    def valider_plan(code: str, corps: object = Depends(_corps_json), session: Session = Depends(_session)):
        return _ecrire_plan(code, session, corps, plan_modifiable.valider)

    @app.post('/api/commandes/{code}/plan/rouvrir')
    def rouvrir_plan(code: str, session: Session = Depends(_session)):
        return _plan(session, lambda: plan_modifiable.rouvrir(session, code))

    @app.get('/api/commandes/{code}/apercu')
    def lire_apercu(code: str, session: Session = Depends(_session)):
        e = apercu.etat(session, code)
        session.commit()
        return JSONResponse({'message': plan_modifiable.INTROUVABLE}, status_code=404) if e is None else e

    @app.get('/api/commandes/{code}/apercu/{nom}')
    def image_apercu(code: str, nom: str, session: Session = Depends(_session)):
        trouve = re.fullmatch(r'([1-9][0-9]{0,3})\.jpg', nom)
        if trouve is None:
            return JSONResponse({'message': plan_modifiable.INTROUVABLE}, status_code=404)
        return _plan(session, lambda: FileResponse(apercu.chemin_image(session, code, int(trouve.group(1))),
                                                   media_type='image/jpeg'))

    @app.post('/api/commandes/{code}/apercu/autre-version')
    def autre_version(code: str, session: Session = Depends(_session)):
        return _plan(session, lambda: apercu.autre_version(session, code))

    @app.post('/api/commandes/{code}/apercu/modifier')
    def modifier_apercu(code: str, session: Session = Depends(_session)):
        return _plan(session, lambda: apercu.modifier(session, code))

    @app.post('/api/commandes/{code}/apercu/reessayer')
    def reessayer_apercu(code: str, session: Session = Depends(_session)):
        return _plan(session, lambda: apercu.reessayer(session, code))

    @app.get('/api/commandes/{code}/images/{nom}')
    def image(code: str, nom: str, session: Session = Depends(_session)):
        try:
            return FileResponse(plan_modifiable.chemin_image(session, code, nom))
        except plan_modifiable.PlanRefuse as e:
            return JSONResponse(e.corps(), status_code=e.statut)

    return app
