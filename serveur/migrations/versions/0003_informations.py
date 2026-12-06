"""Informations : thème, durée, nom de l'étudiant, école et encadreur de la soutenance (écran 2)."""
import sqlalchemy as sa
from alembic import op

revision = '0003_informations'
down_revision = '0002_envoi'
branch_labels = None
depends_on = None

COLONNES = (('theme', sa.String(90)), ('duree', sa.Integer), ('nom_etudiant', sa.String(80)),
            ('ecole', sa.String(120)), ('encadreur', sa.String(80)))


def upgrade():
    for nom, type_ in COLONNES:
        op.add_column('commandes', sa.Column(nom, type_))


def downgrade():
    for nom, _ in reversed(COLONNES):
        op.drop_column('commandes', nom)
