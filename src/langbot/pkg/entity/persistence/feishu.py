import sqlalchemy

from .base import Base


class FeishuIdentity(Base):
    """One Feishu user bound to a local LangBot account."""

    __tablename__ = 'feishu_identities'

    open_id = sqlalchemy.Column(sqlalchemy.String(128), primary_key=True)
    union_id = sqlalchemy.Column(sqlalchemy.String(128), nullable=True)
    tenant_key = sqlalchemy.Column(sqlalchemy.String(64), nullable=True)
    account_uuid = sqlalchemy.Column(
        sqlalchemy.String(36),
        sqlalchemy.ForeignKey('users.uuid', ondelete='CASCADE'),
        nullable=False,
        unique=True,
    )
    display_name = sqlalchemy.Column(sqlalchemy.String(255), nullable=True)
    created_at = sqlalchemy.Column(sqlalchemy.DateTime, nullable=False, server_default=sqlalchemy.func.now())
