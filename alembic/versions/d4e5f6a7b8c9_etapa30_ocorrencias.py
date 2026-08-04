"""etapa30 ocorrencias

Revision ID: d4e5f6a7b8c9
Revises: c1d2e3f4a5b6
Create Date: 2026-06-03
"""
from alembic import op
import sqlalchemy as sa

revision = 'd4e5f6a7b8c9'
down_revision = 'c1d2e3f4a5b6'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('ocorrencias',
        sa.Column('id',           sa.Integer(),     nullable=False),
        sa.Column('client_id',    sa.Integer(),     nullable=False),
        sa.Column('vehicle_id',   sa.Integer(),     nullable=False),
        sa.Column('tipo',         sa.String(50),    nullable=False),
        sa.Column('subtipo',      sa.String(100),   nullable=False),
        sa.Column('id_evento',    sa.Integer(),     nullable=True),
        sa.Column('severidade',   sa.String(10),    nullable=False),
        sa.Column('placa',        sa.String(20),    nullable=True),
        sa.Column('motorista',    sa.String(150),   nullable=True),
        sa.Column('mot_id',       sa.Integer(),     nullable=True),
        sa.Column('velocidade',   sa.Integer(),     nullable=True),
        sa.Column('endereco',     sa.Text(),        nullable=True),
        sa.Column('latitude',     sa.Numeric(10,7), nullable=True),
        sa.Column('longitude',    sa.Numeric(10,7), nullable=True),
        sa.Column('ocorreu_em',   sa.DateTime(),    nullable=False),
        sa.Column('detectado_em', sa.DateTime(),    server_default=sa.text('now()')),
        sa.Column('visto',        sa.Boolean(),     server_default='false'),
        sa.Column('resolvido',    sa.Boolean(),     server_default='false'),
        sa.ForeignKeyConstraint(['client_id'],  ['clients.id'],  ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['vehicle_id'], ['vehicles.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('idx_ocorr_client_data',   'ocorrencias', ['client_id',  'ocorreu_em'])
    op.create_index('idx_ocorr_vehicle_data',  'ocorrencias', ['vehicle_id', 'ocorreu_em'])
    op.create_index('idx_ocorr_nao_resolvido', 'ocorrencias', ['client_id',  'resolvido'])
    op.create_index('ix_ocorrencias_id',       'ocorrencias', ['id'])


def downgrade():
    op.drop_index('ix_ocorrencias_id',       table_name='ocorrencias')
    op.drop_index('idx_ocorr_nao_resolvido', table_name='ocorrencias')
    op.drop_index('idx_ocorr_vehicle_data',  table_name='ocorrencias')
    op.drop_index('idx_ocorr_client_data',   table_name='ocorrencias')
    op.drop_table('ocorrencias')
