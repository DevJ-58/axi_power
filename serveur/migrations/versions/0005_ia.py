"""IA : date du consentement de l'étudiant, et depuis quand la commande attend le quota de l'IA."""
import sqlalchemy as sa
from alembic import op

revision = '0005_ia'
down_revision = '0004_style'
branch_labels = None
depends_on = None

COLONNES = ('consentement_ia_le', 'en_file_depuis')


def upgrade():
    for nom in COLONNES:
        op.add_column('commandes', sa.Column(nom, sa.DateTime(timezone=True)))


def downgrade():
    for nom in reversed(COLONNES):
        op.drop_column('commandes', nom)
