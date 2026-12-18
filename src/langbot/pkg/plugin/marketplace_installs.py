"""Install counts for plugins served by this instance.

The number on a market card is how many times this LangBot installed or
downloaded that extension. Counts copied from LangBot Space are not used.
Rows live in ``marketplace_extension_install``, created by a manual SQL script.
"""

from __future__ import annotations

import logging

import sqlalchemy
from sqlalchemy.exc import ProgrammingError

logger = logging.getLogger(__name__)

_MISSING = 'marketplace_extension_install'


async def counts(ap) -> dict[tuple[str, str, str], int]:
    try:
        result = await ap.persistence_mgr.execute_async(
            sqlalchemy.text('SELECT extension_type, author, name, install_count FROM marketplace_extension_install')
        )
    except ProgrammingError as exc:
        if _MISSING not in str(exc).lower():
            raise
        logger.warning('marketplace install table is missing; counts stay at zero')
        return {}
    return {(str(row[0]), str(row[1]), str(row[2])): int(row[3]) for row in result}


async def record(ap, extension_type: str, author: str, name: str) -> None:
    """Count one install. A missing table must not fail the install itself."""

    kind = str(extension_type or 'plugin').strip() or 'plugin'
    author = str(author or '').strip()
    name = str(name or '').strip()
    if not author or not name:
        return
    try:
        await ap.persistence_mgr.execute_async(
            sqlalchemy.text(
                'INSERT INTO marketplace_extension_install '
                '(extension_type, author, name, install_count) '
                'VALUES (:extension_type, :author, :name, 1) '
                'ON CONFLICT (extension_type, author, name) '
                'DO UPDATE SET install_count = marketplace_extension_install.install_count + 1'
            ),
            {'extension_type': kind, 'author': author, 'name': name},
        )
    except ProgrammingError as exc:
        if _MISSING not in str(exc).lower():
            raise
        logger.warning('marketplace install table is missing; this install was not counted')
    except Exception:
        logger.warning('failed to record marketplace install for %s/%s', author, name, exc_info=True)
