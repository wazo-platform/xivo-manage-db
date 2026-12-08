"""replace control characters in config fields

Revision ID: 9c1e4b2d7a63
Revises: 0783b3ef18e5

"""

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = '9c1e4b2d7a63'
down_revision = '0783b3ef18e5'

# C0, DEL and C1: wazo-confd now refuses them in these fields
CONTROL_CHARACTERS = r'[\x01-\x1f\x7f-\x9f]'

COLUMNS = {
    'agentfeatures': ['preprocess_subroutine'],
    'application_dest_node': ['music_on_hold'],
    'callerid': ['callerdisplay'],
    'conference': ['music_on_hold', 'preprocess_subroutine'],
    'endpoint_sip': ['label'],
    'endpoint_sip_section_option': ['key', 'value'],
    'groupfeatures': ['label', 'preprocess_subroutine'],
    'incall': ['preprocess_subroutine', 'greeting_sound'],
    'ivr': ['greeting_sound', 'menu_sound', 'invalid_sound', 'abort_sound'],
    'meeting': ['name'],
    'moh': ['application'],
    'outcall': ['preprocess_subroutine'],
    'parking_lot': ['music_on_hold'],
    'phone_number': ['caller_id_name'],
    'queuefeatures': ['displayname', 'preprocess_subroutine'],
    'queueskillrule': ['rule'],
    'sccpline': ['cid_name', 'cid_num', 'disallow', 'allow'],
    'tenant': ['record_start_announcement', 'record_stop_announcement'],
    'userfeatures': [
        'firstname',
        'lastname',
        'musiconhold',
        'preprocess_subroutine',
        'callerid',
    ],
    'voicemail': ['fullname', 'email', 'pager'],
}

# every option is a column of its own: all text columns but the key
OPTION_TABLES = {
    'queue': ['name', 'category'],
    'useriax': ['name', 'tenant_uuid'],
}

ARRAY_COLUMNS = {
    'useriax': ['options'],
}


def _text_columns(conn, table, excluded):
    query = sa.text(
        '''
        SELECT column_name FROM information_schema.columns
        WHERE table_schema = current_schema()
        AND table_name = :table
        AND data_type IN ('character varying', 'text')
        '''
    )
    rows = conn.execute(query, {'table': table})
    return [row.column_name for row in rows if row.column_name not in excluded]


def upgrade():
    conn = op.get_bind()

    # the caller ID pattern must end on the closing quote or number
    conn.execute(
        sa.text(
            '''
            UPDATE userfeatures
            SET callerid = regexp_replace(callerid, :pattern, '')
            WHERE callerid ~ :pattern
            '''
        ),
        {'pattern': CONTROL_CHARACTERS + '+$'},
    )

    # the register fields refuse spaces too: drop the characters
    conn.execute(
        sa.text(
            '''
            UPDATE staticiax
            SET var_val = regexp_replace(var_val, :pattern, '', 'g')
            WHERE var_name = 'register' AND var_val ~ :pattern
            '''
        ),
        {'pattern': CONTROL_CHARACTERS},
    )

    conn.execute(
        sa.text(
            '''
            UPDATE dialaction
            SET actionarg1 = regexp_replace(actionarg1, :pattern, ' ', 'g')
            WHERE action = 'sound' AND actionarg1 ~ :pattern
            '''
        ),
        {'pattern': CONTROL_CHARACTERS},
    )

    columns = dict(COLUMNS)
    for table, excluded in OPTION_TABLES.items():
        columns[table] = _text_columns(conn, table, excluded)

    for table, names in columns.items():
        for name in names:
            conn.execute(
                sa.text(
                    f'''
                    UPDATE "{table}"
                    SET "{name}" = regexp_replace("{name}", :pattern, ' ', 'g')
                    WHERE "{name}" ~ :pattern
                    '''
                ),
                {'pattern': CONTROL_CHARACTERS},
            )

    # an escaped space, so that the array text form still parses when the
    # element was left unquoted
    for table, names in ARRAY_COLUMNS.items():
        for name in names:
            conn.execute(
                sa.text(
                    f'''
                    UPDATE "{table}"
                    SET "{name}" = regexp_replace(
                        "{name}"::text, :pattern, :replacement, 'g'
                    )::varchar[]
                    WHERE "{name}"::text ~ :pattern
                    '''
                ),
                {'pattern': CONTROL_CHARACTERS, 'replacement': r'\\ '},
            )

    # wazo-confgend escapes the values: emailbody may hold line breaks
    conn.execute(
        sa.text(
            '''
            UPDATE voicemail
            SET options = (
                SELECT array_agg(
                    ARRAY[regexp_replace(options[i][1], :pattern, ' ', 'g'), options[i][2]]
                    ORDER BY i
                )
                FROM generate_subscripts(options, 1) AS i
            )
            WHERE EXISTS (
                SELECT 1 FROM generate_subscripts(options, 1) AS i
                WHERE options[i][1] ~ :pattern
            )
            '''
        ),
        {'pattern': CONTROL_CHARACTERS},
    )


def downgrade():
    pass
