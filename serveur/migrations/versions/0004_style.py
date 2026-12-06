"""Style : template, palette et nombre de diapos choisis à l'écran 3."""
import sqlalchemy as sa
from alembic import op

revision = '0004_style'
down_revision = '0003_informations'
branch_labels = None
depends_on = None

COLONNES = (('template', sa.String(20)), ('palette', sa.String(10)), ('nb_diapos', sa.Integer))


def upgrade():
    for nom, type_ in COLONNES:
        op.add_column('commandes', sa.Column(nom, type_))


def downgrade():
    for nom, _ in reversed(COLONNES):
        op.drop_column('commandes', nom)
