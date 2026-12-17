"""add user search columns

Revision ID: 5d2a7c81f0e4
Revises: b78fe433b60b

"""

import sqlalchemy as sa
from alembic import op
from psycopg2.extras import execute_values
from unidecode import unidecode

# revision identifiers, used by Alembic.
revision = '5d2a7c81f0e4'
down_revision = 'b78fe433b60b'

BATCH_SIZE = 5000

SOURCE_COLUMNS = ['firstname', 'lastname', 'callerid', 'description']

TRIGRAM_INDEXES = [
    (
        'userfeatures__idx__fullname_normalized_trgm',
        'userfeatures',
        "(firstname_normalized || ' ' || lastname_normalized)",
    ),
    (
        'userfeatures__idx__callerid_normalized_trgm',
        'userfeatures',
        'callerid_normalized',
    ),
    (
        'userfeatures__idx__description_normalized_trgm',
        'userfeatures',
        'description_normalized',
    ),
    ('userfeatures__idx__userfield_trgm', 'userfeatures', 'userfield'),
    ('userfeatures__idx__email_trgm', 'userfeatures', 'email'),
    (
        'userfeatures__idx__mobilephonenumber_trgm',
        'userfeatures',
        'mobilephonenumber',
    ),
    ('userfeatures__idx__outcallerid_trgm', 'userfeatures', 'outcallerid'),
    ('userfeatures__idx__loginclient_trgm', 'userfeatures', 'loginclient'),
    (
        'userfeatures__idx__preprocess_subroutine_trgm',
        'userfeatures',
        'preprocess_subroutine',
    ),
    (
        'userfeatures__idx__subscription_type_trgm',
        'userfeatures',
        '(subscription_type::text)',
    ),
    ('extensions__idx__exten_trgm', 'extensions', 'exten'),
    (
        'linefeatures__idx__provisioningid_trgm',
        'linefeatures',
        '(provisioningid::text)',
    ),
]


def upgrade():
    for column in SOURCE_COLUMNS:
        op.add_column(
            'userfeatures',
            sa.Column(
                f'{column}_normalized', sa.Text, nullable=False, server_default=''
            ),
        )

    _fill_normalized_columns()

    for name, table, expression in TRIGRAM_INDEXES:
        op.create_index(
            name,
            table,
            [sa.text(f'{expression} gin_trgm_ops')],
            postgresql_using='gin',
        )


def _fill_normalized_columns():
    users = sa.sql.table(
        'userfeatures',
        sa.sql.column('id'),
        *[sa.sql.column(column) for column in SOURCE_COLUMNS],
    )
    conn = op.get_bind()
    cursor = conn.connection.cursor()

    assignments = ', '.join(
        f'{column}_normalized = v.{column}' for column in SOURCE_COLUMNS
    )
    update = (
        f'UPDATE userfeatures SET {assignments} '
        f'FROM (VALUES %s) AS v (id, {", ".join(SOURCE_COLUMNS)}) '
        'WHERE userfeatures.id = v.id'
    )

    last_id = 0
    while True:
        rows = conn.execute(
            sa.select(users)
            .where(users.c.id > last_id)
            .order_by(users.c.id)
            .limit(BATCH_SIZE)
        ).fetchall()
        if not rows:
            break

        values = [
            (user_id, *[_romanize(source) for source in sources])
            for user_id, *sources in rows
        ]
        execute_values(cursor, update, values, page_size=BATCH_SIZE)
        last_id = rows[-1].id


def _romanize(text):
    # must give the same copies as xivo-dao's romanize
    return ' '.join(unidecode(text or '').split())


def downgrade():
    for name, table, _ in TRIGRAM_INDEXES:
        op.drop_index(name, table_name=table)

    for column in SOURCE_COLUMNS:
        op.drop_column('userfeatures', f'{column}_normalized')
