"""Découpage du document en grandes parties et comparaison avec le plan attendu pour son type."""
import re
from dataclasses import asdict, dataclass

from extraction.modele import DocumentExtrait
from extraction.texte import normaliser

_INTRO = ('introduction', 'Introduction', ('introduction', 'introduction generale'))
_CONCLUSION = ('conclusion', 'Conclusion', ('conclusion', 'conclusion generale', 'recommandations', 'perspectives'))

# (rôle, nom affiché, mots-clés normalisés : minuscules, sans accents)
PLANS_MODELES: dict[str, list[tuple[str, str, tuple[str, ...]]]] = {
    'memoire': [
        _INTRO,
        ('cadre', 'Revue de littérature', ('revue', 'litterature', 'cadre theorique', "etat de l'art",
                                           'literature review')),
        ('methodologie', 'Méthodologie', ('methodologie', 'materiel et methode', 'materiel et methodes', 'methodes',
                                          'approche methodologique', 'methodology', 'methods')),
        ('resultats', 'Résultats', ('resultats', 'results', 'analyse des resultats', 'presentation des resultats')),
        ('discussion', 'Discussion', ('discussion', 'interpretation')),
        _CONCLUSION,
    ],
    'rapport_stage': [
        _INTRO,
        ('structure', "Présentation de la structure d'accueil", ("presentation de l'entreprise", "structure d'accueil",
                                                                 "l'entreprise", "organisme d'accueil", 'company')),
        ('activites', 'Déroulement du stage', ('deroulement', 'activites', 'missions', 'taches', 'travaux realises',
                                               'tasks', 'activities')),
        ('bilan', 'Apports et difficultés', ('apports', 'difficultes', 'bilan', 'acquis', 'lessons', 'skills',
                                             'challenges')),
        _CONCLUSION,
    ],
    'expose': [
        _INTRO,
        ('developpement', 'Développement', ()),  # toute partie sans rôle reconnu
        _CONCLUSION,
    ],
    'projet': [
        ('contexte', 'Contexte et problème', ('contexte', 'probleme', 'problematique', 'constat', 'background')),
        ('objectifs', 'Objectifs', ('objectifs', 'objectives', 'buts')),
        ('solution', 'Solution proposée', ('solution', 'proposition', 'approche', 'concept')),
        ('moyens', 'Moyens et planning', ('moyens', 'budget', 'planning', 'calendrier', 'ressources',
                                          "plan d'action")),
        _CONCLUSION,
    ],
}

HORS_PRESENTATION = ('dedicace', 'remerciements', 'remerciement', 'sommaire', 'table des matieres',
                     'liste des figures', 'liste des tableaux', 'liste des sigles', 'liste des abreviations',
                     'sigles et abreviations', 'resume', 'abstract', 'bibliographie', 'references',
                     'references bibliographiques', 'webographie', 'annexe', 'annexes', 'glossaire',
                     'dedication', 'acknowledgements', 'acknowledgments', 'table of contents', 'contents',
                     'list of figures', 'list of tables', 'list of abbreviations', 'abbreviations', 'bibliography',
                     'appendix', 'appendices', 'glossary')

DEBUT = 'Début du document'
RE_NUMEROTATION = re.compile(
    r'^\s*(?:(?:chapitre|partie|section)\s+[\w]+\s*[:.\-–]?|\d+(?:\.\d+)*\.?|[ivxlc]+\s*[.\-–)]|[a-h][.)])\s*')


@dataclass
class Partie:
    titre: str
    niveau: int
    premier_bloc: int
    dernier_bloc: int
    pages: tuple[int, int]
    mots: int
    role: str | None = None
    hors_presentation: bool = False


@dataclass
class Structure:
    type_document: str
    parties: list[Partie]
    manquantes: list[str]

    def vers_dict(self) -> dict:
        return asdict(self)


def _contient(titre: str, cle: str) -> bool:
    return re.search(r'(?<!\w)' + re.escape(cle) + r'(?!\w)', titre) is not None


def _titre_nu(titre: str) -> str:
    return RE_NUMEROTATION.sub('', normaliser(titre)).strip()


def _roles(titre: str, plan) -> list[str]:
    """Tous les rôles d'un titre : « Résultats et discussion » remplit Résultats et Discussion."""
    t = _titre_nu(titre)
    return [role for role, _, cles in plan if any(_contient(t, c) for c in cles)]


def _role(titre: str, plan) -> str | None:
    roles = _roles(titre, plan)
    return roles[0] if roles else None


def _hors_presentation(titre: str) -> bool:
    t = _titre_nu(titre)
    return any(_contient(t, c) for c in HORS_PRESENTATION)


def structurer(doc: DocumentExtrait, type_document: str) -> Structure:
    plan = PLANS_MODELES[type_document]
    niveaux = [b.niveau for b in doc.blocs if b.type == 'titre' and b.niveau]
    haut = min(niveaux) if niveaux else None
    # le titre du document seul à son niveau : les vraies parties sont au niveau suivant
    if haut is not None and niveaux.count(haut) == 1:
        suivants = sorted({n for n in niveaux if n > haut})
        if suivants and niveaux.count(suivants[0]) >= 2:
            haut = suivants[0]

    groupes: list[tuple[str, list]] = []
    for b in doc.blocs:
        if b.type == 'titre' and b.niveau == haut:
            groupes.append((b.texte, [b]))
        elif groupes:
            groupes[-1][1].append(b)
        else:
            groupes.append((DEBUT, [b]))

    parties = []
    for titre, blocs in groupes:
        p = Partie(titre, haut or 1, blocs[0].id, blocs[-1].id, (blocs[0].page, blocs[-1].page),
                   sum(len(b.texte.split()) for b in blocs))
        if titre != DEBUT:
            if _hors_presentation(titre):
                p.hors_presentation = True
            else:
                p.role = _role(titre, plan)
                if p.role is None and type_document == 'expose':
                    p.role = 'developpement'
        parties.append(p)

    recus = {r for p in parties if not p.hors_presentation and p.titre != DEBUT for r in _roles(p.titre, plan)}
    recus |= {p.role for p in parties if p.role}
    # un rôle traité dans un sous-titre (« 2.1 Objectifs ») n'est pas manquant ; les annexes ne comptent pas
    for p in parties:
        if p.hors_presentation:
            continue
        for b in doc.blocs:
            if p.premier_bloc < b.id <= p.dernier_bloc and b.type == 'titre':
                recus.update(_roles(b.texte, plan))
    manquantes = [nom for role, nom, _ in plan if role not in recus]
    return Structure(type_document, parties, manquantes)
