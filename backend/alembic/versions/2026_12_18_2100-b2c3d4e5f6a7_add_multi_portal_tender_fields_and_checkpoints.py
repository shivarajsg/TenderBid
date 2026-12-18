"""Add multi-portal tender fields and source checkpoints

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-12-18 21:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'b2c3d4e5f6a7'
down_revision: Union[str, None] = 'a1b2c3d4e5f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _json_type():
    return sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql')


def upgrade() -> None:
    # Extend tenders table with multi-portal provenance, geographic, status, and audit fields
    op.add_column('tenders', sa.Column('origin_portal', sa.String(length=50), nullable=True))
    op.add_column('tenders', sa.Column('aggregator_source', sa.String(length=50), nullable=True))
    op.add_column('tenders', sa.Column('state', sa.String(length=100), nullable=True))
    op.add_column('tenders', sa.Column('city', sa.String(length=100), nullable=True))
    op.add_column('tenders', sa.Column('department', sa.String(length=255), nullable=True))
    op.add_column('tenders', sa.Column('tender_type', sa.String(length=100), nullable=True))
    op.add_column(
        'tenders',
        sa.Column('tender_status', sa.String(length=50), server_default='OPEN', nullable=False),
    )
    op.add_column('tenders', sa.Column('source_references', _json_type(), nullable=True))
    op.add_column('tenders', sa.Column('corrigenda', _json_type(), nullable=True))
    op.add_column('tenders', sa.Column('award_info', _json_type(), nullable=True))
    op.add_column('tenders', sa.Column('audit_trail', _json_type(), nullable=True))

    op.create_index('ix_tenders_origin_portal', 'tenders', ['origin_portal'], unique=False)
    op.create_index('ix_tenders_aggregator_source', 'tenders', ['aggregator_source'], unique=False)
    op.create_index('ix_tenders_state', 'tenders', ['state'], unique=False)
    op.create_index('ix_tenders_city', 'tenders', ['city'], unique=False)
    op.create_index('ix_tenders_tender_status', 'tenders', ['tender_status'], unique=False)

    # Backfill origin_portal & aggregator_source safely on existing rows
    op.execute(
        """
        UPDATE tenders
        SET origin_portal = source_portal
        WHERE origin_portal IS NULL
          AND source_portal IN ('GEM', 'CPPP', 'OPEN_GOV', 'MANUAL', 'KPPP', 'IREPS', 'GEPNIC')
        """
    )
    op.execute(
        """
        UPDATE tenders
        SET aggregator_source = source_portal
        WHERE aggregator_source IS NULL
          AND source_portal IN ('TENDERKART', 'APIFY', 'TENDER_IMPULSE')
        """
    )

    # Create tender_source_checkpoints table
    op.create_table(
        'tender_source_checkpoints',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('source_name', sa.String(length=50), nullable=False),
        sa.Column('source_type', sa.String(length=20), server_default='OFFICIAL', nullable=False),
        sa.Column('enabled', sa.Boolean(), server_default='true', nullable=False),
        sa.Column('last_synced_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('last_success_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('last_cursor', sa.String(length=512), nullable=True),
        sa.Column('last_page', sa.Integer(), nullable=True),
        sa.Column('last_status', sa.String(length=50), nullable=True),
        sa.Column('consecutive_failures', sa.Integer(), server_default='0', nullable=False),
        sa.Column('circuit_open_until', sa.DateTime(timezone=True), nullable=True),
        sa.Column('last_error', sa.Text(), nullable=True),
        sa.Column('stats', _json_type(), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_tender_source_checkpoints_source_name', 'tender_source_checkpoints', ['source_name'], unique=True)


def downgrade() -> None:
    op.drop_index('ix_tender_source_checkpoints_source_name', table_name='tender_source_checkpoints')
    op.drop_table('tender_source_checkpoints')

    op.drop_index('ix_tenders_tender_status', table_name='tenders')
    op.drop_index('ix_tenders_city', table_name='tenders')
    op.drop_index('ix_tenders_state', table_name='tenders')
    op.drop_index('ix_tenders_aggregator_source', table_name='tenders')
    op.drop_index('ix_tenders_origin_portal', table_name='tenders')

    op.drop_column('tenders', 'audit_trail')
    op.drop_column('tenders', 'award_info')
    op.drop_column('tenders', 'corrigenda')
    op.drop_column('tenders', 'source_references')
    op.drop_column('tenders', 'tender_status')
    op.drop_column('tenders', 'tender_type')
    op.drop_column('tenders', 'department')
    op.drop_column('tenders', 'city')
    op.drop_column('tenders', 'state')
    op.drop_column('tenders', 'aggregator_source')
    op.drop_column('tenders', 'origin_portal')
