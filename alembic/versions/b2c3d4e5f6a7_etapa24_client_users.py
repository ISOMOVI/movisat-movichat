"""etapa24_client_users

Revision ID: b2c3d4e5f6a7
Revises: a9f3e1b2c4d5
Create Date: 2026-06-03

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.sql import table, column, text


revision = 'b2c3d4e5f6a7'
down_revision = 'a9f3e1b2c4d5'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'client_users',
        sa.Column('id',         sa.Integer(), primary_key=True),
        sa.Column('client_id',  sa.Integer(), sa.ForeignKey('clients.id', ondelete='CASCADE'), nullable=False),
        sa.Column('nome',       sa.String(100), nullable=False),
        sa.Column('login',      sa.String(50),  nullable=False, unique=True),
        sa.Column('senha_hash', sa.Text(),       nullable=False),
        sa.Column('cpf',        sa.String(14),  nullable=True),
        sa.Column('telefone',   sa.String(20),  nullable=True),
        sa.Column('is_owner',   sa.Boolean(),   server_default='false', nullable=False),
        sa.Column('ativo',      sa.Boolean(),   server_default='true',  nullable=False),
        sa.Column('criado_em',  sa.DateTime(),  server_default=sa.text('now()')),
    )
    op.create_index('idx_client_users_client', 'client_users', ['client_id'])
    op.create_index('idx_client_users_login',  'client_users', ['login'])

    # Migrar owners existentes (login + senha_hash da tabela clients)
    op.execute("""
        INSERT INTO client_users (client_id, nome, login, senha_hash, is_owner, ativo, criado_em)
        SELECT id, nome, login, senha_hash, true, ativo, criado_em
        FROM clients
        WHERE login IS NOT NULL AND senha_hash IS NOT NULL
          AND login != 'admin'
    """)


def downgrade():
    op.drop_index('idx_client_users_login',  table_name='client_users')
    op.drop_index('idx_client_users_client', table_name='client_users')
    op.drop_table('client_users')
