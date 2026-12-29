"""Align database field constraints with the application models."""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "8e4f2c7a91bd"
down_revision: Union[str, Sequence[str], None] = "fdd531a9b6a4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("UsersTable") as batch_op:
        batch_op.alter_column("email", existing_type=sa.String(50), type_=sa.String(254), existing_nullable=False)
        batch_op.alter_column("hashed_password", existing_type=sa.String(), type_=sa.String(255), existing_nullable=False)
        batch_op.create_check_constraint("ck_users_username_length", "length(username) BETWEEN 3 AND 30")
        batch_op.create_check_constraint("ck_users_email_length", "length(email) BETWEEN 3 AND 254")
        batch_op.create_check_constraint("ck_users_password_hash_length", "length(hashed_password) BETWEEN 1 AND 255")

    with op.batch_alter_table("PredictionsTable") as batch_op:
        batch_op.alter_column("modelused", existing_type=sa.String(), type_=sa.String(100), existing_nullable=False)
        batch_op.create_index("ix_PredictionsTable_owner_id", ["owner_id"], unique=False)
        batch_op.create_check_constraint("ck_predictions_model_length", "length(modelused) BETWEEN 1 AND 100")


def downgrade() -> None:
    with op.batch_alter_table("PredictionsTable") as batch_op:
        batch_op.drop_constraint("ck_predictions_model_length", type_="check")
        batch_op.drop_index("ix_PredictionsTable_owner_id")
        batch_op.alter_column("modelused", existing_type=sa.String(100), type_=sa.String(), existing_nullable=False)

    with op.batch_alter_table("UsersTable") as batch_op:
        batch_op.drop_constraint("ck_users_password_hash_length", type_="check")
        batch_op.drop_constraint("ck_users_email_length", type_="check")
        batch_op.drop_constraint("ck_users_username_length", type_="check")
        batch_op.alter_column("hashed_password", existing_type=sa.String(255), type_=sa.String(), existing_nullable=False)
        batch_op.alter_column("email", existing_type=sa.String(254), type_=sa.String(50), existing_nullable=False)