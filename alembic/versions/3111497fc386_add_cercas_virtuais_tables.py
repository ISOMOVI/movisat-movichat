"""add cercas virtuais tables

Revision ID: 3111497fc386
Revises: d4e5f6a7b8c9
Create Date: 2026-07-14 11:35:39.790254

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import geoalchemy2


# revision identifiers, used by Alembic.
revision: str = '3111497fc386'
down_revision: Union[str, None] = 'd4e5f6a7b8c9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# NOTA: o autogenerate original detectou várias diferenças de schema
# não relacionadas (drift acumulado — drop de spatial_ref_sys, senha_hash,
# idx_positions_endereco_trgm, etc). Removidas manualmente — esta migration
# cuida SOMENTE das 3 tabelas novas de cercas virtuais.


def upgrade() -> None:
    op.create_table('cercas',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('client_id', sa.Integer(), nullable=False),
    sa.Column('nome', sa.String(length=100), nullable=False),
    sa.Column('tipo', sa.String(length=10), nullable=False),
    sa.Column('geom', geoalchemy2.types.Geometry(srid=4326, dimension=2, from_text='ST_GeomFromEWKT', name='geometry', nullable=False), nullable=False),
    sa.Column('raio_m', sa.Integer(), nullable=True),
    sa.Column('ativo', sa.Boolean(), nullable=True),
    sa.Column('criado_em', sa.DateTime(), server_default=sa.text('now()'), nullable=True),
    sa.ForeignKeyConstraint(['client_id'], ['clients.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    # NOTA: sem op.create_index pro geom aqui de propósito — GeoAlchemy2 já cria
    # o índice GIST automaticamente (evento after_create) quando a tabela é criada
    # via op.create_table(); um create_index explícito duplicava e quebrava (idx_cercas_geom já existe).
    op.create_index(op.f('ix_cercas_client_id'), 'cercas', ['client_id'], unique=False)
    op.create_index(op.f('ix_cercas_id'), 'cercas', ['id'], unique=False)

    op.create_table('cerca_eventos',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('cerca_id', sa.Integer(), nullable=False),
    sa.Column('vehicle_id', sa.Integer(), nullable=False),
    sa.Column('tipo', sa.String(length=10), nullable=False),
    sa.Column('latitude', sa.String(length=20), nullable=True),
    sa.Column('longitude', sa.String(length=20), nullable=True),
    sa.Column('criado_em', sa.DateTime(), server_default=sa.text('now()'), nullable=True),
    sa.ForeignKeyConstraint(['cerca_id'], ['cercas.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['vehicle_id'], ['vehicles.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_cerca_eventos_cerca_id'), 'cerca_eventos', ['cerca_id'], unique=False)
    op.create_index(op.f('ix_cerca_eventos_criado_em'), 'cerca_eventos', ['criado_em'], unique=False)
    op.create_index(op.f('ix_cerca_eventos_id'), 'cerca_eventos', ['id'], unique=False)
    op.create_index(op.f('ix_cerca_eventos_vehicle_id'), 'cerca_eventos', ['vehicle_id'], unique=False)

    op.create_table('cerca_veiculos',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('cerca_id', sa.Integer(), nullable=False),
    sa.Column('vehicle_id', sa.Integer(), nullable=False),
    sa.Column('criado_em', sa.DateTime(), server_default=sa.text('now()'), nullable=True),
    sa.ForeignKeyConstraint(['cerca_id'], ['cercas.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['vehicle_id'], ['vehicles.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_cerca_veiculos_cerca_id'), 'cerca_veiculos', ['cerca_id'], unique=False)
    op.create_index(op.f('ix_cerca_veiculos_id'), 'cerca_veiculos', ['id'], unique=False)
    op.create_index(op.f('ix_cerca_veiculos_vehicle_id'), 'cerca_veiculos', ['vehicle_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_cerca_veiculos_vehicle_id'), table_name='cerca_veiculos')
    op.drop_index(op.f('ix_cerca_veiculos_id'), table_name='cerca_veiculos')
    op.drop_index(op.f('ix_cerca_veiculos_cerca_id'), table_name='cerca_veiculos')
    op.drop_table('cerca_veiculos')

    op.drop_index(op.f('ix_cerca_eventos_vehicle_id'), table_name='cerca_eventos')
    op.drop_index(op.f('ix_cerca_eventos_id'), table_name='cerca_eventos')
    op.drop_index(op.f('ix_cerca_eventos_criado_em'), table_name='cerca_eventos')
    op.drop_index(op.f('ix_cerca_eventos_cerca_id'), table_name='cerca_eventos')
    op.drop_table('cerca_eventos')

    op.drop_index(op.f('ix_cercas_id'), table_name='cercas')
    op.drop_index(op.f('ix_cercas_client_id'), table_name='cercas')
    # idx_cercas_geom removido automaticamente pelo GeoAlchemy2 no drop_table (ver nota no upgrade)
    op.drop_table('cercas')
