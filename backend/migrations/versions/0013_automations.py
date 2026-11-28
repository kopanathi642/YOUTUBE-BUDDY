"""automations: n8n-style Growth automations, their runs and the notices they leave

Revision ID: 0013
Revises: 0012
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg

revision = '0013'
down_revision = '0012'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('automations',
        sa.Column('id', pg.UUID(as_uuid=True), primary_key=True),
        sa.Column('workspace_id', pg.UUID(as_uuid=True), sa.ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False),
        sa.Column('created_by', pg.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='SET NULL')),
        sa.Column('name', sa.String(120), nullable=False),
        sa.Column('enabled', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('graph', pg.JSONB(), nullable=False, server_default='{}'),
        sa.Column('state', pg.JSONB(), nullable=False, server_default='{}'),
        sa.Column('next_run_at', sa.DateTime(timezone=True)),
        sa.Column('last_run_at', sa.DateTime(timezone=True)),
        sa.Column('last_status', sa.String(12)),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_index('ix_automations_workspace_id', 'automations', ['workspace_id'])
    op.create_index('ix_automations_next_run_at', 'automations', ['next_run_at'])
    op.create_table('automation_runs',
        sa.Column('id', pg.UUID(as_uuid=True), primary_key=True),
        sa.Column('automation_id', pg.UUID(as_uuid=True), sa.ForeignKey('automations.id', ondelete='CASCADE'), nullable=False),
        sa.Column('workspace_id', pg.UUID(as_uuid=True), sa.ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False),
        sa.Column('trigger', sa.String(12), nullable=False, server_default='manual'),
        sa.Column('status', sa.String(12), nullable=False, server_default='queued'),
        sa.Column('nodes', pg.JSONB(), nullable=False, server_default='{}'),
        sa.Column('summary', pg.JSONB(), nullable=False, server_default='{}'),
        sa.Column('error', sa.String(500)),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('finished_at', sa.DateTime(timezone=True)))
    op.create_index('ix_automation_runs_automation_id', 'automation_runs', ['automation_id'])
    op.create_index('ix_automation_runs_workspace_id', 'automation_runs', ['workspace_id'])
    op.create_index('ix_automation_runs_created_at', 'automation_runs', ['created_at'])
    op.create_table('automation_notices',
        sa.Column('id', pg.UUID(as_uuid=True), primary_key=True),
        sa.Column('workspace_id', pg.UUID(as_uuid=True), sa.ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False),
        sa.Column('automation_id', pg.UUID(as_uuid=True), sa.ForeignKey('automations.id', ondelete='SET NULL')),
        sa.Column('run_id', pg.UUID(as_uuid=True), sa.ForeignKey('automation_runs.id', ondelete='SET NULL')),
        sa.Column('title', sa.String(200), nullable=False),
        sa.Column('items', pg.JSONB(), nullable=False, server_default='[]'),
        sa.Column('emailed', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('read_at', sa.DateTime(timezone=True)),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_index('ix_automation_notices_workspace_id', 'automation_notices', ['workspace_id'])
    op.create_index('ix_automation_notices_created_at', 'automation_notices', ['created_at'])


def downgrade() -> None:
    op.drop_table('automation_notices')
    op.drop_table('automation_runs')
    op.drop_table('automations')
