import sqlalchemy

from .base import Base


class ProductFeedback(Base):
    """Sidebar feedback kept on this instance when Space telemetry is off."""

    __tablename__ = 'product_feedback'

    id = sqlalchemy.Column(sqlalchemy.Integer, primary_key=True, autoincrement=True)
    account_email = sqlalchemy.Column(sqlalchemy.String(255), nullable=True)
    content = sqlalchemy.Column(sqlalchemy.Text, nullable=False)
    attachments = sqlalchemy.Column(sqlalchemy.Text, nullable=True)
    created_at = sqlalchemy.Column(sqlalchemy.DateTime, nullable=False, server_default=sqlalchemy.func.now())
