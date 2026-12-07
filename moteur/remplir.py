"""Remplir les diapos d'une partie : un appel à l'IA par partie, réponse contrôlée par le code.

L'IA reçoit le texte anonymisé de la partie (chaque bloc avec sa page), la liste des tableaux et
des images, les diapos du plan et les formes permises. Le code vérifie le nombre de diapos, les
formes, les longueurs (après remise des vrais noms), le budget des notes et les chiffres.
"""
from collections.abc import Callable
from pathlib import Path

from extraction.modele import DocumentExtrait
from extraction.structure import Structure
from moteur.anonymisation import reinjecter
from moteur.formes import LIMITES, Ressources, diapo_generateur, erreurs_forme, ressources, textes_de
from moteur.ia import ESSAIS
from moteur.nombres import absents
from moteur.notes import dans_le_budget
from moteur.plan import LANGUES
from moteur.repartition import PartiePlan

MOTS_MAX_ENTREE = 15000

SCHEMA_REMPLIR = {
    'type': 'object',
    'properties': {'diapos': {'type': 'array', 'items': {
        'type': 'object',
        'properties': {'forme': {'type': 'string'}, 'titre': {'type': 'string'}, 'notes': {'type': 'string'},
                       'contenu': {'type': 'object'}},
        'required': ['forme', 'titre', 'notes', 'contenu']}}},
    'required': ['diapos'],
}

REGLES_FORMES = {
    'points_cles': 'contenu = {"puces": [{"titre", "texte"}]}, de 2 à 5 puces',
    'chiffres_cles': 'contenu = {"valeurs": [{"valeur", "libelle"}]}, de 2 à 4 chiffres recopiés du texte',
    'processus': 'contenu = {"etapes": [{"titre", "texte"}]}, de 3 à 5 étapes',
    'cycle': 'contenu = {"etapes": ["texte court"]}, de 3 à 5 étapes',
    'avant_apres': 'contenu = {"avant": {"titre", "points": [...]}, "apres": {"titre", "points": [...]}}, '
                   '2 à 4 points de chaque côté',
    'question': 'contenu = {"texte": une question du document recopiée exactement, "sous_texte": court}',
    'tableau': 'contenu = {"tableau": identifiant, "rangees": [numéros], "colonnes": [numéros]}, '
               '5 rangées et 5 colonnes au plus ; le code recopie les cellules',
    'graphique': 'contenu = {"tableau": identifiant, "categories": colonne, "valeurs": colonne de nombres, '
                 '"rangees": [numéros], "forme": "barres", "colonnes", "ligne" ou "anneau", "serie": nom court, '
                 '"chiffre" facultatif : {"valeur", "libelle"}} ; le code lit les nombres dans le tableau',
    'texte_image': 'contenu = {"image": identifiant, "texte"} ; la légende est celle du document',
    'galerie': 'contenu = {"images": [identifiants]}, de 2 à 4 images',
}


def blocs_partie(structure: Structure, partie: PartiePlan) -> set[int]:
    ids = set()
    for i in partie.indices:
        p = structure.parties[i]
        ids |= set(range(p.premier_bloc, p.dernier_bloc + 1))
    return ids


def ressources_partie(doc: DocumentExtrait, structure: Structure, partie: PartiePlan) -> Ressources:
    return ressources(doc, blocs_partie(structure, partie))


def _entrees(doc: DocumentExtrait, ids: set[int]) -> list[tuple[int | None, str]]:
    """(page, texte) de chaque bloc de la partie ; tableaux et images annoncés avec leur identifiant."""
    images = {b.id for b in doc.blocs if b.type == 'image'}
    legendes = {b.lie_a: b.texte for b in doc.blocs if b.id in ids and b.type == 'legende'}
    sortie = []
    for b in doc.blocs:
        if b.id not in ids:
            continue
        if b.type == 'tableau' and b.lignes:
            rangs = '\n'.join(f"{i} : {' | '.join(c or '' for c in ligne)}" for i, ligne in enumerate(b.lignes))
            sortie.append((b.page, f'[tableau {b.id}, p. {b.page}]\n{rangs}'))
        elif b.type == 'image' and b.image:
            legende = f' : {legendes[b.id]}' if legendes.get(b.id) else ''
            sortie.append((b.page, f'[image {b.id}, p. {b.page}{legende}]'))
        elif b.type == 'legende' and b.lie_a in images:
            continue  # déjà dans l'annonce de l'image
        elif (b.texte or '').strip():
            sortie.append((b.page, f'[p. {b.page}] {b.texte}' if b.page else b.texte))
    return sortie


def _mots(entrees) -> int:
    return sum(len(t.split()) for _, t in entrees)


def _pages_citees(plan: dict) -> set[int]:
    return {p for d in plan.get('diapos') or [] for p in d.get('pages') or []}


def texte_partie(doc: DocumentExtrait, structure: Structure, partie: PartiePlan, plan: dict) -> str:
    """Le texte de la partie, MOTS_MAX_ENTREE mots au plus : sinon seulement les pages citées par les
    diapos ; si c'est encore trop, chaque page est raccourcie à parts égales."""
    entrees = _entrees(doc, blocs_partie(structure, partie))
    if _mots(entrees) > MOTS_MAX_ENTREE:
        citees = _pages_citees(plan)
        entrees = [(p, t) for p, t in entrees if p in citees]
    if _mots(entrees) > MOTS_MAX_ENTREE:
        pages = sorted({p for p, _ in entrees}, key=lambda p: (p is None, p or 0))
        part, reste, coupees = MOTS_MAX_ENTREE // max(len(pages), 1), {}, []
        for p in pages:
            reste[p] = part
        for p, t in entrees:
            mots = t.split()
            garde = mots[:reste[p]]
            reste[p] -= len(garde)
            if garde:
                coupees.append((p, ' '.join(garde) + (' […]' if len(garde) < len(mots) else '')))
        entrees = coupees
    return '\n\n'.join(t for _, t in entrees)


def consigne_remplir(langue: str, formes: list[str], mots_notes: int, table: dict[str, str] | None = None) -> str:
    regles = '\n'.join(f'- {f} : {REGLES_FORMES[f]}' for f in formes if f in REGLES_FORMES)
    limites = ', '.join(f'{k} {v}' for k, v in LIMITES.items())
    reperes = ', '.join(f'{k} = {len(v)} caractères' for k, v in (table or {}).items())
    if reperes:
        limites += f". Chaque repère compte pour la longueur du vrai nom : {reperes}"
    return (
        "Tu aides un étudiant à préparer la soutenance de son document. Voici une partie de ce document ; "
        "chaque passage commence par sa page, par exemple [p. 12]. Les tableaux et les images y sont "
        "annoncés avec leur identifiant, par exemple [tableau 12, p. 4] ou [image 7, p. 5 : légende].\n"
        "Remplis exactement les diapos du plan données plus bas, dans le même ordre : une diapo de réponse "
        "par diapo du plan. Tu peux reformuler légèrement un titre, sans en changer l'idée.\n"
        f"Pour chaque diapo, choisis une forme parmi celles-ci et remplis son contenu :\n{regles}\n"
        f"Longueurs maximales en caractères : {limites}.\n"
        "N'écris que ce qui est dans le texte : ni idée, ni exemple, ni chiffre ajouté. Ne calcule aucun "
        "nombre (ni total, ni écart, ni moyenne) : recopie les chiffres tels qu'ils sont écrits.\n"
        "Les repères entre crochets comme [ÉTUDIANT-1] remplacent des noms : garde-les tels quels. "
        "N'écris jamais [E-MAIL] ni [TÉLÉPHONE].\n"
        f"Le champ notes est le texte que l'étudiant dira à l'oral pendant la diapo, environ {mots_notes} mots, "
        "rédigé à la première personne, en phrases simples.\n"
        f"Écris tous les textes {LANGUES.get(langue, LANGUES['fr'])}.")


def _pages_source(doc: DocumentExtrait, pages: list[int]) -> str:
    """Le texte des pages de la diapo et de la page suivante (un paragraphe peut chevaucher deux pages)."""
    voulues = {q for p in pages for q in (p, p + 1)}
    return ' '.join(doc.textes_pages[q - 1] for q in sorted(voulues) if 1 <= q <= len(doc.textes_pages))


def _ecrit(rep: dict) -> str:
    return ' '.join(t for _, t in textes_de(rep) if isinstance(t, str)) + ' ' + str(rep.get('notes') or '')


def chiffres_absents(rep: dict, plan_diapo: dict, doc: DocumentExtrait) -> list[str]:
    return absents(_ecrit(rep), _pages_source(doc, plan_diapo.get('pages') or []))


def verifier_remplir(plan: dict, r: Ressources, doc: DocumentExtrait, table: dict[str, str],
                     mots_notes: int) -> Callable[[dict], str | None]:
    attendues = plan.get('diapos') or []

    def mesure(texte: str) -> int:
        return len(reinjecter(texte, table))

    def verifier(reponse: dict, essai: int = 1) -> str | None:
        diapos = reponse.get('diapos')
        if not isinstance(diapos, list) or len(diapos) != len(attendues):
            return f'Donne exactement {len(attendues)} diapos, dans l’ordre du plan.'
        for k, (rep, voulue) in enumerate(zip(diapos, attendues), start=1):
            try:
                erreurs = erreurs_forme(rep, r, mesure)
                if not erreurs:
                    diapo_generateur(rep, r, Path('images'))  # la conversion ne doit jamais planter plus tard
            except (KeyError, TypeError, AttributeError, IndexError, ValueError):
                erreurs = ['contenu mal formé : respecte exactement la forme demandée.']
            if erreurs:
                return f'Diapo {k} : {erreurs[0]}'
            if not dans_le_budget(str(rep.get('notes') or ''), mots_notes):
                return f'Diapo {k} : les notes doivent faire environ {mots_notes} mots.'
            if essai < ESSAIS:  # au dernier essai, un chiffre absent bloque la diapo au lieu de tout faire échouer
                manquants = chiffres_absents(rep, voulue, doc)
                if manquants:
                    return (f"Diapo {k} : {', '.join(manquants)} n'est pas écrit dans ses pages. "
                            "Recopie seulement les chiffres du texte, sans calculer.")
        return None

    verifier.avec_essai = True
    return verifier


def source(pages: list[int]) -> str:
    pages = sorted(set(pages))
    if not pages:
        return ''
    if len(pages) == 1:
        return f'p. {pages[0]}'
    if pages == list(range(pages[0], pages[-1] + 1)):
        return f'p. {pages[0]}-{pages[-1]}'
    return 'p. ' + ', '.join(map(str, pages))


def diapos_finales(reponse: dict, plan: dict, r: Ressources, doc: DocumentExtrait,
                   dossier_images: Path) -> list[dict]:
    """Diapos au format du générateur, avec notes, source, et bloquee si des chiffres restent absents."""
    sortie = []
    for rep, voulue in zip(reponse['diapos'], plan.get('diapos') or []):
        d = diapo_generateur(rep, r, dossier_images)
        d['notes'] = rep.get('notes') or ''
        d['source'] = source(voulue.get('pages') or [])
        manquants = chiffres_absents(rep, voulue, doc)
        if manquants:
            d['bloquee'] = {'raison': 'chiffre_inconnu', 'nombres': manquants}
        sortie.append(d)
    return sortie


def entree_remplir(doc: DocumentExtrait, structure: Structure, partie: PartiePlan, plan: dict) -> str:
    """Ce qui est envoyé à l'IA : la partie du plan (une ligne JSON), puis le texte de la partie."""
    import json
    tete = {'partie': plan.get('titre', ''), 'accroche': plan.get('accroche', ''),
            'diapos': [{'titre': d['titre'], 'pages': d['pages']} for d in plan.get('diapos') or []]}
    return json.dumps(tete, ensure_ascii=False) + '\n\n' + texte_partie(doc, structure, partie, plan)
