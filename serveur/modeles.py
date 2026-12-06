"""Tables du socle. Les autres (plans, paiements…) arrivent avec l'étape qui s'en sert."""
import enum
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Enum, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class StatutCommande(str, enum.Enum):
    creee = 'creee'
    en_analyse = 'en_analyse'
    plan_pret = 'plan_pret'
    apercu_pret = 'apercu_pret'
    paiement_attente = 'paiement_attente'
    payee = 'payee'
    livree = 'livree'
    echec = 'echec'
    expiree = 'expiree'


class EtatTache(str, enum.Enum):
    attente = 'attente'
    en_cours = 'en_cours'
    faite = 'faite'
    echec = 'echec'


def _date(**kw):
    return mapped_column(DateTime(timezone=True), **kw)


class Commande(Base):
    __tablename__ = 'commandes'
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True)
    whatsapp: Mapped[str | None] = mapped_column(String(20))        # donné à l'écran 2
    type_document: Mapped[str | None] = mapped_column(String(20))
    langue: Mapped[str | None] = mapped_column(String(2))
    theme: Mapped[str | None] = mapped_column(String(90))              # écran 2
    duree: Mapped[int | None] = mapped_column(Integer)                 # minutes
    nom_etudiant: Mapped[str | None] = mapped_column(String(80))
    ecole: Mapped[str | None] = mapped_column(String(120))
    encadreur: Mapped[str | None] = mapped_column(String(80))
    template: Mapped[str | None] = mapped_column(String(20))           # écran 3
    palette: Mapped[str | None] = mapped_column(String(10))
    nb_diapos: Mapped[int | None] = mapped_column(Integer)
    consentement_ia_le: Mapped[datetime | None] = _date()          # accord de l'étudiant (écran 3)
    en_file_depuis: Mapped[datetime | None] = _date()              # attend le quota de l'IA
    nom_fichier: Mapped[str | None] = mapped_column(String(255))
    taille: Mapped[int | None] = mapped_column(Integer)                # octets
    refus: Mapped[str | None] = mapped_column(String(20))              # clé de extraction.refus.MESSAGES
    pages: Mapped[int | None] = mapped_column(Integer)
    prix: Mapped[int | None] = mapped_column(Integer)
    statut: Mapped[StatutCommande] = mapped_column(Enum(StatutCommande, name='statut_commande'))
    regenerations: Mapped[int] = mapped_column(Integer, default=0, server_default='0')
    expiration: Mapped[datetime] = _date()
    cree_le: Mapped[datetime] = _date(server_default=func.now())


class Fichier(Base):
    __tablename__ = 'fichiers'
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    commande_id: Mapped[int | None] = mapped_column(ForeignKey('commandes.id', ondelete='SET NULL'))
    role: Mapped[str] = mapped_column(String(20))
    chemin: Mapped[str] = mapped_column(Text)
    supprimer_le: Mapped[datetime] = _date()
    supprime_le: Mapped[datetime | None] = _date()


class Tache(Base):
    __tablename__ = 'taches'
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    type: Mapped[str] = mapped_column(String(40))
    commande_id: Mapped[int | None] = mapped_column(ForeignKey('commandes.id', ondelete='CASCADE'))
    donnees: Mapped[dict] = mapped_column(JSONB, default=dict, server_default='{}')
    etat: Mapped[EtatTache] = mapped_column(Enum(EtatTache, name='etat_tache'),
                                            default=EtatTache.attente, server_default='attente')
    essais: Mapped[int] = mapped_column(Integer, default=0, server_default='0')
    erreur: Mapped[str | None] = mapped_column(Text)
    executer_apres: Mapped[datetime] = _date(server_default=func.now())
    cree_le: Mapped[datetime] = _date(server_default=func.now())
    prise_le: Mapped[datetime | None] = _date()


class Tarif(Base):
    __tablename__ = 'tarifs'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    pages_min: Mapped[int] = mapped_column(Integer)
    pages_max: Mapped[int] = mapped_column(Integer)
    prix: Mapped[int] = mapped_column(Integer)


class Journal(Base):
    __tablename__ = 'journal'
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    quand: Mapped[datetime] = _date(server_default=func.now())
    niveau: Mapped[str] = mapped_column(String(10))
    action: Mapped[str] = mapped_column(String(60))
    detail: Mapped[dict] = mapped_column(JSONB, default=dict, server_default='{}')
