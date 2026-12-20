"""Verified wallets, one refund per payment, transaction confirmation

- customers.wallet_verified_at: a payment can be created only after the
  customer proves wallet ownership with a signature. Existing customers
  start as not verified and verify once in the web app.
- refunds.payment_id becomes unique: one refund per payment.
- failure_reason / transaction_submitted_at: data for the asynchronous
  confirmation of blockchain transactions.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-20
"""

from alembic import op
import sqlalchemy as sa


revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "customers",
        sa.Column("wallet_verified_at", sa.DateTime(timezone=True), nullable=True)
    )

    op.add_column(
        "blockchain_transactions",
        sa.Column("failure_reason", sa.String(length=255), nullable=True)
    )

    op.add_column(
        "refunds",
        sa.Column("transaction_submitted_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "refunds",
        sa.Column("failure_reason", sa.String(length=255), nullable=True)
    )

    # One refund per payment
    op.drop_index("ix_refunds_payment_id", table_name="refunds")
    op.create_unique_constraint(
        "refunds_payment_id_key",
        "refunds",
        ["payment_id"]
    )


def downgrade():
    op.drop_constraint("refunds_payment_id_key", "refunds", type_="unique")
    op.create_index(
        "ix_refunds_payment_id",
        "refunds",
        ["payment_id"],
        unique=False
    )

    op.drop_column("refunds", "failure_reason")
    op.drop_column("refunds", "transaction_submitted_at")
    op.drop_column("blockchain_transactions", "failure_reason")
    op.drop_column("customers", "wallet_verified_at")
