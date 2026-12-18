"""Persist an auditable reason on each manual and electronic tenant payment."""
from alembic import op
import sqlalchemy as sa

revision = "0048_payment_reason_type"
down_revision = "0047_termination_notice_link"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("payments", naming_convention={
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        }) as batch:
        batch.add_column(sa.Column(
            "charge_type", sa.String(40), nullable=False,
            server_default="UNALLOCATED",
        ))
        batch.create_check_constraint(
            "ck_payment_charge_type",
            "charge_type IN ('UNALLOCATED','RENT','WATER','ELECTRICITY','GARBAGE','INTERNET',"
            "'SECURITY_DEPOSIT','MAINTENANCE','PARKING','CLEANING','DAMAGE','LATE_FEE','MISCELLANEOUS')",
        )


def downgrade():
    with op.batch_alter_table("payments", naming_convention={
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        }) as batch:
        batch.drop_constraint("ck_payment_charge_type", type_="check")
        batch.drop_column("charge_type")
