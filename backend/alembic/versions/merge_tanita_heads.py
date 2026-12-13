"""Merge Tanita measurement and notification outcome migration heads."""


revision = "merge_tanita_heads"
down_revision = ("add_tanita_measurements", "drop_whatsapp_cross_domain_fks")
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass