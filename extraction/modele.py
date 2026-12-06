"""Données produites par l'extraction, enregistrables en JSON."""
from dataclasses import asdict, dataclass, field
from typing import Literal

TypeBloc = Literal['titre', 'paragraphe', 'tableau', 'image', 'legende']


@dataclass
class Bloc:
    id: int
    type: TypeBloc
    page: int | None
    texte: str = ''
    niveau: int | None = None          # titres : 1 = le plus haut
    lignes: list[list[str]] | None = None  # tableaux
    image: str | None = None           # chemin du PNG, relatif au dossier des images
    lie_a: int | None = None           # légende : id du tableau ou de l'image
    gras: bool = False


@dataclass
class DocumentExtrait:
    source: Literal['docx', 'pdf']
    pages: int
    blocs: list[Bloc]
    textes_pages: list[str]            # indice 0 = page 1
    pages_sans_texte: list[int] = field(default_factory=list)
    version: int = 1

    def vers_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def depuis_dict(cls, d: dict) -> 'DocumentExtrait':
        d = dict(d)
        d['blocs'] = [Bloc(**b) for b in d['blocs']]
        return cls(**d)
