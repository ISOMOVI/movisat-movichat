"""add notification preferences and deve_trocar_senha

Revision ID: 5a7cebfff3db
Revises: 3111497fc386
Create Date: 2026-07-14 13:13:56.956330

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '5a7cebfff3db'
down_revision: Union[str, None] = '3111497fc386'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# NOTA: mesmo drift de schema pré-existente e não relacionado detectado na
# migration anterior (3111497fc386) apareceu de novo no autogenerate (drop de
# spatial_ref_sys, senha_hash, idx_positions_endereco_trgm, etc). Removido
# manualmente de novo — esta migration cuida só de notification_preferences
# e client_users.deve_trocar_senha.
#
# Também corrigido: o autogenerate esqueceu server_default na coluna nova
# NOT NULL — sem isso, o ADD COLUMN falha em tabela com linhas existentes
# (client_users já tem dados reais).


def upgrade() -> None:
    op.create_table('notification_preferences',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('client_user_id', sa.Integer(), nullable=False),
    sa.Column('canal', sa.String(length=20), nullable=False),
    sa.Column('tipo_evento', sa.String(length=50), nullable=False),
    sa.Column('habilitado', sa.Boolean(), nullable=False),
    sa.Column('atualizado_em', sa.DateTime(), server_default=sa.text('now()'), nullable=True),
    sa.ForeignKeyConstraint(['client_user_id'], ['client_users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('client_user_id', 'canal', 'tipo_evento', name='uq_notif_pref_user_canal_tipo')
    )
    op.create_index(op.f('ix_notification_preferences_client_user_id'), 'notification_preferences', ['client_user_id'], unique=False)
    op.create_index(op.f('ix_notification_preferences_id'), 'notification_preferences', ['id'], unique=False)

    op.add_column('client_users', sa.Column('deve_trocar_senha', sa.Boolean(), server_default=sa.false(), nullable=False))


def downgrade() -> None:
    op.drop_column('client_users', 'deve_trocar_senha')

    op.drop_index(op.f('ix_notification_preferences_id'), table_name='notification_preferences')
    op.drop_index(op.f('ix_notification_preferences_client_user_id'), table_name='notification_preferences')
    op.drop_table('notification_preferences')
