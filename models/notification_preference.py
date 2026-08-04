from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, UniqueConstraint, func
from database import Base


class NotificationPreference(Base):
    __tablename__ = "notification_preferences"
    __table_args__ = (
        UniqueConstraint("client_user_id", "canal", "tipo_evento", name="uq_notif_pref_user_canal_tipo"),
    )

    id             = Column(Integer, primary_key=True, index=True)
    client_user_id = Column(Integer, ForeignKey("client_users.id", ondelete="CASCADE"), nullable=False, index=True)
    canal          = Column(String(20), nullable=False)  # 'push' | 'whatsapp' | 'email'
    tipo_evento    = Column(String(50), nullable=False)  # 'alertas_rastreador' | 'eventos_cerca' | 'relatorio_mensal' | ...
    habilitado     = Column(Boolean, default=True, nullable=False)
    atualizado_em  = Column(DateTime, server_default=func.now(), onupdate=func.now())
