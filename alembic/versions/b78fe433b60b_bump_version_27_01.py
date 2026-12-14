"""bump_version_27_01

Revision ID: b78fe433b60b
Revises: 9c1e4b2d7a63

"""

import sqlalchemy as sa

from alembic import op


# revision identifiers, used by Alembic.
revision = 'b78fe433b60b'
down_revision = '9c1e4b2d7a63'


def upgrade():
    infos = sa.sql.table('infos', sa.sql.column('wazo_version'))
    op.execute(infos.update().values(wazo_version='27.01'))


def downgrade():
    pass
