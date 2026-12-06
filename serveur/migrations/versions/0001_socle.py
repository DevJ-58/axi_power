"""Socle : commandes, fichiers, tâches, tarifs, journal + les 4 tarifs du cahier des charges."""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = '0001_socle'
down_revision = None
branch_labels = None
depends_on = None

STATUTS = ('creee', 'en_analyse', 'plan_pret', 'apercu_pret', 'paiement_attente',
           'payee', 'livree', 'echec', 'expiree')
ETATS = ('attente', 'en_cours', 'faite', 'echec')


def _date(nom, defaut=False, nul=False):
    return sa.Column(nom, sa.DateTime(timezone=True), nullable=nul,
                     server_default=sa.func.now() if defaut else None)


def upgrade():
    op.create_table(
        'commandes',
        sa.Column('id', sa.BigInteger, primary_key=True),
        sa.Column('code', sa.String(32), nullable=False, unique=True),
        sa.Column('whatsapp', sa.String(20), nullable=False),
        sa.Column('type_document', sa.String(20), nullable=False),
        sa.Column('langue', sa.String(2), nullable=False),
        sa.Column('pages', sa.Integer),
        sa.Column('prix', sa.Integer),
        sa.Column('statut', sa.Enum(*STATUTS, name='statut_commande'), nullable=False),
        sa.Column('regenerations', sa.Integer, nullable=False, server_default='0'),
        _date('expiration'),
        _date('cree_le', defaut=True),
    )
    op.create_table(
        'fichiers',
        sa.Column('id', sa.BigInteger, primary_key=True),
        sa.Column('commande_id', sa.BigInteger, sa.ForeignKey('commandes.id', ondelete='SET NULL')),
        sa.Column('role', sa.String(20), nullable=False),
        sa.Column('chemin', sa.Text, nullable=False),
        _date('supprimer_le'),
        _date('supprime_le', nul=True),
    )
    op.create_index('ix_fichiers_a_supprimer', 'fichiers', ['supprimer_le'],
                    postgresql_where=sa.text('supprime_le IS NULL'))
    op.create_table(
        'taches',
        sa.Column('id', sa.BigInteger, primary_key=True),
        sa.Column('type', sa.String(40), nullable=False),
        sa.Column('commande_id', sa.BigInteger, sa.ForeignKey('commandes.id', ondelete='CASCADE')),
        sa.Column('donnees', JSONB, nullable=False, server_default='{}'),
        sa.Column('etat', sa.Enum(*ETATS, name='etat_tache'), nullable=False, server_default='attente'),
        sa.Column('essais', sa.Integer, nullable=False, server_default='0'),
        sa.Column('erreur', sa.Text),
        _date('executer_apres', defaut=True),
        _date('cree_le', defaut=True),
        _date('prise_le', nul=True),
    )
    op.create_index('ix_taches_a_prendre', 'taches', ['executer_apres', 'id'],
                    postgresql_where=sa.text("etat = 'attente'"))
    tarifs = op.create_table(
        'tarifs',
        sa.Column('id', sa.Integer, primary_key=True),
        sa.Column('pages_min', sa.Integer, nullable=False),
        sa.Column('pages_max', sa.Integer, nullable=False),
        sa.Column('prix', sa.Integer, nullable=False),
    )
    op.create_table(
        'journal',
        sa.Column('id', sa.BigInteger, primary_key=True),
        _date('quand', defaut=True),
        sa.Column('niveau', sa.String(10), nullable=False),
        sa.Column('action', sa.String(60), nullable=False),
        sa.Column('detail', JSONB, nullable=False, server_default='{}'),
    )
    op.bulk_insert(tarifs, [
        {'pages_min': 1, 'pages_max': 20, 'prix': 3000},
        {'pages_min': 21, 'pages_max': 50, 'prix': 5000},
        {'pages_min': 51, 'pages_max': 100, 'prix': 8000},
        {'pages_min': 101, 'pages_max': 200, 'prix': 12000},
    ])


def downgrade():
    for t in ('journal', 'tarifs', 'taches', 'fichiers', 'commandes'):
        op.drop_table(t)
    sa.Enum(name='etat_tache').drop(op.get_bind())
    sa.Enum(name='statut_commande').drop(op.get_bind())
