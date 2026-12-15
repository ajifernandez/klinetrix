"""Remove retired add-on catalog and clinic activation records.

Invoice snapshots, usage counters and plan-change audit logs remain for historical billing evidence.
This data deletion is intentionally irreversible; restore from a database backup to undo it.
"""

from alembic import op
import sqlalchemy as sa


revision = "remove_retired_addons"
down_revision = "google_oauth_identities"
branch_labels = None
depends_on = None


RETIRED_CODES = (
    "insurer_gateway",
    "signature_pad",
    "patient_invoicing",
    "video_consultation",
    "e_signature",
    "medical_imaging",
    "calendar_sync",
    "lab_integration",
    "waiting_room",
)


def upgrade():
    connection = op.get_bind()
    for code in RETIRED_CODES:
        connection.execute(
            sa.text("DELETE FROM clinic_addons WHERE addon_code = :code"), {"code": code}
        )
        connection.execute(
            sa.text("DELETE FROM addons WHERE code = :code"), {"code": code}
        )

    inspector = sa.inspect(connection)
    for table, column, index_name in (
        ("users", "ical_token", "ix_users_ical_token"),
        ("clinic_memberships", "ical_token", "ix_clinic_memberships_ical_token"),
    ):
        if table not in inspector.get_table_names():
            continue
        indexes = {index["name"] for index in inspector.get_indexes(table)}
        if index_name in indexes:
            op.drop_index(index_name, table_name=table)
        columns = {column_info["name"] for column_info in inspector.get_columns(table)}
        if column in columns:
            with op.batch_alter_table(table) as batch_op:
                batch_op.drop_column(column)


def downgrade():
    raise RuntimeError(
        "Retired add-on catalog and clinic activation data were intentionally deleted; "
        "restore from a database backup before downgrading."
    )