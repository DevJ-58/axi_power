"""Envoi : une commande naît au dépôt du fichier, avant le numéro WhatsApp ; nom, taille et refus du fichier."""
import sqlalchemy as sa
from alembic import op

revision = '0002_envoi'
down_revision = '0001_socle'
branch_labels = None
depends_on = None


def upgrade():
    for colonne in ('whatsapp', 'type_document', 'langue'):
        op.alter_column('commandes', colonne, nullable=True)
    op.add_column('commandes', sa.Column('nom_fichier', sa.String(255)))
    op.add_column('commandes', sa.Column('taille', sa.Integer))
    op.add_column('commandes', sa.Column('refus', sa.String(20)))


def downgrade():
    for colonne in ('refus', 'taille', 'nom_fichier'):
        op.drop_column('commandes', colonne)
    for colonne in ('whatsapp', 'type_document', 'langue'):
        op.alter_column('commandes', colonne, nullable=False)
