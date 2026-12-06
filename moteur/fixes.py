"""Notes des diapos sans contenu à remplir : couverture, sommaire, intercalaires, conclusion.

Un seul appel à l'IA, à partir du plan déjà écrit (titres, accroches, conclusion). Les chiffres des
notes sont comparés avec tout le document, avec la même règle que les diapos : redemandés 2 fois,
tolérés au 3e essai (une alerte le dira).
"""
import json
from collections.abc import Callable

from extraction.modele import DocumentExtrait
from moteur.nombres import absents
from moteur.notes import dans_le_budget
from moteur.plan import LANGUES

ESSAIS_CHIFFRES = 2

SCHEMA_FIXES = {
    'type': 'object',
    'properties': {'couverture': {'type': 'string'}, 'sommaire': {'type': 'string'},
                   'intercalaires': {'type': 'array', 'items': {'type': 'string'}},
                   'conclusion': {'type': 'string'}},
    'required': ['couverture', 'sommaire', 'intercalaires', 'conclusion'],
}


def entree_fixes(plan: dict, langue: str) -> str:
    donnees = {
        'langue': langue,
        'parties': [{'numero': k + 1, 'titre': p['titre'], 'accroche': p.get('accroche', ''),
                     'diapos': [d['titre'] for d in p.get('diapos') or []]}
                    for k, p in enumerate(plan.get('parties') or [])],
        'conclusion': plan.get('conclusion') or None,
    }
    return json.dumps(donnees, ensure_ascii=False, indent=1)


def consigne_fixes(langue: str, mots: dict[str, int]) -> str:
    inter = (f"intercalaires : une phrase de transition par partie, dans l'ordre, environ {mots['intercalaire']} mots "
             "chacune" if mots.get('intercalaire') else 'intercalaires : liste vide')
    concl = (f"conclusion : ce que l'étudiant dit pendant la conclusion, environ {mots['conclusion']} mots"
             if mots.get('conclusion') else 'conclusion : texte vide (pas de conclusion)')
    return (
        "Tu prépares ce qu'un étudiant dira à l'oral pendant les diapos sans contenu de sa soutenance, à "
        "partir du plan reçu. Rédige à la première personne, en phrases simples :\n"
        f"- couverture : présentation du sujet, environ {mots['couverture']} mots ;\n"
        f"- sommaire : annonce du plan, environ {mots['sommaire']} mots ;\n"
        f"- {inter} ;\n- {concl}.\n"
        "N'invente rien : aucune idée, aucun chiffre, aucun nom qui ne soit dans le plan. "
        "Les repères entre crochets comme [ÉTUDIANT-1] remplacent des noms : garde-les tels quels. "
        "N'écris jamais [E-MAIL] ni [TÉLÉPHONE]. "
        f"Écris tous les textes {LANGUES.get(langue, LANGUES['fr'])}.")


def _ecrit(rep: dict) -> str:
    return ' '.join([str(rep.get('couverture') or ''), str(rep.get('sommaire') or ''),
                     *map(str, rep.get('intercalaires') or []), str(rep.get('conclusion') or '')])


def fixes_absents(rep: dict, doc: DocumentExtrait) -> list[str]:
    return absents(_ecrit(rep), ' '.join(doc.textes_pages))


def verifier_fixes(plan: dict, doc: DocumentExtrait, mots: dict[str, int]) -> Callable[[dict], str | None]:
    """mots : budget par rôle ; 0 pour intercalaire (trame courte) ou conclusion (absente) = texte vide attendu."""
    nb_inter = len(plan.get('parties') or []) if mots.get('intercalaire') else 0
    appels = 0

    def verifier(rep: dict) -> str | None:
        nonlocal appels
        appels += 1
        for role in ('couverture', 'sommaire'):
            if not dans_le_budget(rep.get(role) or '', mots[role]):
                return f'Les notes de {role} doivent faire environ {mots[role]} mots.'
        inter = rep.get('intercalaires')
        if not isinstance(inter, list) or len(inter) != nb_inter:
            return f'Donne exactement {nb_inter} phrases d’intercalaire.'
        if any(not isinstance(t, str) or not dans_le_budget(t, mots['intercalaire']) for t in inter):
            return f"Chaque phrase d'intercalaire doit faire environ {mots['intercalaire']} mots."
        concl = rep.get('conclusion') or ''
        if mots.get('conclusion') and not dans_le_budget(concl, mots['conclusion']):
            return f"Les notes de conclusion doivent faire environ {mots['conclusion']} mots."
        if not mots.get('conclusion') and concl.strip():
            return 'Pas de conclusion : laisse le champ conclusion vide.'
        if any(i in _ecrit(rep) for i in ('[E-MAIL]', '[TÉLÉPHONE]')):
            return "N'écris jamais [E-MAIL] ni [TÉLÉPHONE]."
        if appels <= ESSAIS_CHIFFRES:
            manquants = fixes_absents(rep, doc)
            if manquants:
                return f"{', '.join(manquants)} n'est pas écrit dans le document. N'écris que ses chiffres."
        return None

    return verifier
