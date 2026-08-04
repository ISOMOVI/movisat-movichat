"""etapas_25_27_28_rd_ocioso_motoristas

Revision ID: a9f3e1b2c4d5
Revises: d762fc609b8e
Create Date: 2026-06-03

"""
from alembic import op
import sqlalchemy as sa

revision = 'a9f3e1b2c4d5'
down_revision = 'd762fc609b8e'
branch_labels = None
depends_on = None


def upgrade():
    # Etapa 25 — veículos RD
    op.add_column('vehicles', sa.Column('is_redundant', sa.Boolean(), server_default='false', nullable=False))

    # Etapa 27-pre — separar tempo ocioso e desligado no summary
    op.add_column('vehicle_daily_summary', sa.Column('tempo_ocioso_min',   sa.Integer(), server_default='0', nullable=False))
    op.add_column('vehicle_daily_summary', sa.Column('tempo_desligado_min', sa.Integer(), server_default='0', nullable=False))

    # Etapa 28 — motoristas auto-registro
    op.create_table(
        'motoristas',
        sa.Column('id',               sa.Integer(), primary_key=True),
        sa.Column('client_id',        sa.Integer(), sa.ForeignKey('clients.id', ondelete='CASCADE'), nullable=False),
        sa.Column('nome',             sa.String(100), nullable=False),
        sa.Column('ultima_vez_visto', sa.DateTime(), nullable=True),
        sa.Column('ativo',            sa.Boolean(), server_default='true', nullable=False),
        sa.UniqueConstraint('client_id', 'nome', name='uq_motoristas_client_nome'),
    )
    op.create_index('idx_motoristas_client', 'motoristas', ['client_id'])


def downgrade():
    op.drop_index('idx_motoristas_client', table_name='motoristas')
    op.drop_table('motoristas')
    op.drop_column('vehicle_daily_summary', 'tempo_desligado_min')
    op.drop_column('vehicle_daily_summary', 'tempo_ocioso_min')
    op.drop_column('vehicles', 'is_redundant')
