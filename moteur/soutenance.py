"""Assembler soutenance.json (le format que le générateur lit déjà) et les alertes pour l'écran Plan.

Les repères ([ÉTUDIANT-1]…) sont remplacés par les vrais noms ici, et seulement ici.
"""
import difflib
import re

from moteur.anonymisation import reinjecter
from moteur.formes import LIMITES
from serveur.style import PALETTES

RESSEMBLANCE = 0.8
TITRE_COURT_MAX = 28
POLICES = {'titres': 'Syne', 'texte': 'Manrope'}
TYPES = {
    'fr': {'memoire': 'Soutenance de mémoire', 'rapport_stage': 'Rapport de stage', 'expose': 'Exposé',
           'projet': 'Soutenance de projet'},
    'en': {'memoire': 'Thesis defence', 'rapport_stage': 'Internship report', 'expose': 'Presentation',
           'projet': 'Project defence'},
}
_HORS_TEXTE = ('type', 'notes', 'source', 'image', 'video', 'bloquee', 'forme')


def _textes(valeur) -> list[str]:
    if isinstance(valeur, str):
        return [valeur]
    if isinstance(valeur, list):
        return [t for v in valeur for t in _textes(v)]
    if isinstance(valeur, dict):
        return [t for k, v in valeur.items() if k not in _HORS_TEXTE for t in _textes(v)]
    return []


def _normal(diapo: dict) -> str:
    return re.sub(r'[^\w]+', ' ', ' '.join(_textes(diapo)).lower()).strip()


def doublons(parties: list[list[dict]]) -> list[dict]:
    """Une alerte par diapo qui ressemble à 80 % ou plus à une diapo précédente."""
    vues, sortie = [], []
    for k, diapos in enumerate(parties, start=1):
        for j, d in enumerate(diapos, start=1):
            texte = _normal(d)
            for (k0, j0), autre in vues:
                if texte and difflib.SequenceMatcher(None, texte, autre).ratio() >= RESSEMBLANCE:
                    sortie.append({'type': 'doublon', 'diapo': {'partie': k, 'rang': j},
                                   'message': f'Cette diapo ressemble beaucoup à la diapo {j0} de la partie {k0}.'})
                    break
            vues.append(((k, j), texte))
    return sortie


def alertes(analyse: dict, parties: list[list[dict]], fixes_absents: list[str] = ()) -> list[dict]:
    sortie = []
    for k, diapos in enumerate(parties, start=1):
        for j, d in enumerate(diapos, start=1):
            if (d.get('bloquee') or {}).get('raison') == 'chiffre_inconnu':
                nombres = ', '.join(d['bloquee']['nombres'])
                sortie.append({'type': 'chiffre_inconnu', 'diapo': {'partie': k, 'rang': j},
                               'message': f'Vérifie ce chiffre : {nombres}. Il n’est pas écrit dans tes pages.'})
    if fixes_absents:
        sortie.append({'type': 'chiffre_inconnu', 'diapo': None,
                       'message': f"Vérifie ce chiffre dans tes notes : {', '.join(fixes_absents)}."})
    sortie += doublons(parties)
    for titre in analyse.get('manquantes') or []:
        sortie.append({'type': 'manquante', 'diapo': None,
                       'message': f'Ton document n’a pas de partie « {titre} ».'})
    ecart = analyse.get('ecart')
    if ecart:
        sortie.append({'type': 'ecart', 'diapo': None,
                       'message': f"Tu as demandé {ecart['demande']} diapos ; ton document en permet "
                                  f"{ecart['possible']} sans rien inventer."})
    return sortie


def type_soutenance(type_document: str, langue: str) -> str:
    return TYPES.get(langue, TYPES['fr']).get(type_document, TYPES['fr']['memoire'])


def titre_court(theme: str) -> str:
    theme = ' '.join((theme or '').split())
    if len(theme) <= TITRE_COURT_MAX:
        return theme
    coupe = theme[:TITRE_COURT_MAX + 1].rsplit(' ', 1)[0]
    return coupe if len(coupe) <= TITRE_COURT_MAX else theme[:TITRE_COURT_MAX]


def assembler_soutenance(commande, analyse: dict, parties_remplies: list[list[dict]], fixes: dict,
                         logo: str | None) -> dict:
    plan = analyse['plan']
    meta = {'type': type_soutenance(commande.type_document, commande.langue), 'titre': commande.theme,
            'titre_court': titre_court(commande.theme), 'auteur': commande.nom_etudiant,
            'ecole': commande.ecole, 'encadreur': commande.encadreur}
    if logo:
        meta['logo'] = logo
    conclusion = dict(plan.get('conclusion') or {})
    if conclusion and fixes.get('conclusion'):
        conclusion['notes'] = fixes['conclusion']
    soutenance = {
        'langue': commande.langue, 'palette': dict(PALETTES[commande.palette]), 'polices': dict(POLICES),
        'trame': analyse['trame'], 'meta': meta,
        'parties': [{'titre': p['titre'], 'accroche': p.get('accroche', ''), 'diapos': diapos}
                    for p, diapos in zip(plan['parties'], parties_remplies)],
        'conclusion': conclusion,
        'notes_fixes': {'couverture': fixes.get('couverture', ''), 'sommaire': fixes.get('sommaire', ''),
                        'intercalaires': list(fixes.get('intercalaires') or [])},
        'merci': {},
    }
    soutenance = reinjecter(soutenance, analyse.get('table') or {})
    for partie in soutenance['parties']:  # « la légende du document, ou aucune » : jamais coupée
        for d in partie['diapos']:
            for porteur in [d] + list(d.get('images') or []):
                if len(porteur.get('legende') or '') > LIMITES['legende']:
                    del porteur['legende']
    return soutenance
