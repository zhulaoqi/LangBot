"""Browser likes for the local plugin catalog.

Rows live in ``marketplace_extension_like``. The table is instance-wide, like the
catalog itself, and is created by a manual SQL script.
"""

from __future__ import annotations

import logging

import sqlalchemy
from sqlalchemy.exc import ProgrammingError

logger = logging.getLogger(__name__)

_MISSING = 'marketplace_extension_like'


def _fingerprint(value: object) -> str:
    text = str(value or '').strip()
    if not text or len(text) > 128 or any(ord(char) < 32 for char in text):
        raise ValueError('fingerprint')
    return text


async def counts(ap) -> dict[tuple[str, str, str], int]:
    try:
        result = await ap.persistence_mgr.execute_async(
            sqlalchemy.text(
                'SELECT extension_type, author, name, COUNT(*) '
                'FROM marketplace_extension_like GROUP BY extension_type, author, name'
            )
        )
    except ProgrammingError as exc:
        if _MISSING not in str(exc).lower():
            raise
        logger.warning('marketplace likes table is missing; counts stay at zero')
        return {}
    return {(str(row[0]), str(row[1]), str(row[2])): int(row[3]) for row in result}


async def liked(ap, fingerprint: str) -> list[dict]:
    token = _fingerprint(fingerprint)
    try:
        result = await ap.persistence_mgr.execute_async(
            sqlalchemy.text(
                'SELECT extension_type, author, name FROM marketplace_extension_like '
                'WHERE fingerprint = :fingerprint ORDER BY author, name'
            ),
            {'fingerprint': token},
        )
    except ProgrammingError as exc:
        if _MISSING not in str(exc).lower():
            raise
        logger.warning('marketplace likes table is missing; like status is empty')
        return []
    return [{'type': str(row[0]), 'extension_id': f'{row[1]}/{row[2]}'} for row in result]


async def set_like(ap, extension_type: str, author: str, name: str, fingerprint: str, liked_now: bool) -> int:
    token = _fingerprint(fingerprint)
    kind = str(extension_type or 'plugin').strip() or 'plugin'
    params = {'fingerprint': token, 'extension_type': kind, 'author': author, 'name': name}
    try:
        if liked_now:
            await ap.persistence_mgr.execute_async(
                sqlalchemy.text(
                    'INSERT INTO marketplace_extension_like (fingerprint, extension_type, author, name) '
                    'VALUES (:fingerprint, :extension_type, :author, :name) '
                    'ON CONFLICT (fingerprint, extension_type, author, name) DO NOTHING'
                ),
                params,
            )
        else:
            await ap.persistence_mgr.execute_async(
                sqlalchemy.text(
                    'DELETE FROM marketplace_extension_like '
                    'WHERE fingerprint = :fingerprint AND extension_type = :extension_type '
                    'AND author = :author AND name = :name'
                ),
                params,
            )
        result = await ap.persistence_mgr.execute_async(
            sqlalchemy.text(
                'SELECT COUNT(*) FROM marketplace_extension_like '
                'WHERE extension_type = :extension_type AND author = :author AND name = :name'
            ),
            params,
        )
    except ProgrammingError as exc:
        if _MISSING in str(exc).lower():
            raise RuntimeError('marketplace likes table is missing; run sql/V202612181205__marketplace_likes.sql') from exc
        raise
    row = result.first()
    return int(row[0] if row is not None else 0)
