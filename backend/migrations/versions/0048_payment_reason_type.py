"""Persist an auditable reason on each manual and electronic tenant payment."""
from alembic import op
import sqlalchemy as sa

revision = "0048_payment_reason_type"
down_revision = "0047_termination_notice_link"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("payments", sa.Column(
        "charge_type", sa.String(40), nullable=False, server_default="UNALLOCATED"
    ))
    op.create_check_constraint(
        "ck_payment_charge_type",
        "payments",
        "charge_type IN ('UNALLOCATED','RENT','WATER','ELECTRICITY','GARBAGE','INTERNET',"
        "'SECURITY_DEPOSIT','MAINTENANCE','PARKING','CLEANING','DAMAGE','LATE_FEE','MISCELLANEOUS')",
    )


def downgrade():
    op.drop_constraint("ck_payment_charge_type", "payments", type_="check")
    op.drop_column("payments", "charge_type")
