"""etapa28 motId RFID iButton tracking

Revision ID: c1d2e3f4a5b6
Revises: b2c3d4e5f6a7
Create Date: 2026-06-03
"""
from alembic import op
import sqlalchemy as sa

revision = 'c1d2e3f4a5b6'
down_revision = 'b2c3d4e5f6a7'
branch_labels = None
depends_on = None


def upgrade():
    # mot_id no status atual (ID numérico do cartão RFID/iButton do motorista)
    op.add_column('vehicle_current_status',
        sa.Column('mot_id', sa.Integer(), nullable=True))

    # mot_id nas posições históricas
    op.add_column('positions',
        sa.Column('mot_id', sa.Integer(), nullable=True))

    # id_externo na tabela de motoristas: número do cartão RFID/iButton
    op.add_column('motoristas',
        sa.Column('id_externo', sa.Integer(), nullable=True))
    op.create_index('idx_motoristas_id_externo', 'motoristas', ['client_id', 'id_externo'])


def downgrade():
    op.drop_index('idx_motoristas_id_externo', table_name='motoristas')
    op.drop_column('motoristas', 'id_externo')
    op.drop_column('positions', 'mot_id')
    op.drop_column('vehicle_current_status', 'mot_id')
