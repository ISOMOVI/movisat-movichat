"""funcao_usada em chat_sessions

Revision ID: e5f6a7b8c9d0
Revises: 5a7cebfff3db
Create Date: 2026-07-15
"""
from alembic import op
import sqlalchemy as sa

revision = 'e5f6a7b8c9d0'
down_revision = '5a7cebfff3db'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('chat_sessions', sa.Column('funcao_usada', sa.String(50), nullable=True))


def downgrade():
    op.drop_column('chat_sessions', 'funcao_usada')
