"""RLS-aware session management.

The security contract for the whole system lives here:

* The runtime engine connects as ``velora_app`` (no RLS bypass).
* Before any query runs, the transaction sets ``app.current_company_id`` (and
  optionally the ``app.is_super_admin`` / ``app.access_context`` flags) with
  ``SET LOCAL``. ``SET LOCAL`` is scoped to the transaction and reset on
  COMMIT/ROLLBACK, so tenant context can never leak between requests.

M2 will source these values from verified JWT claims. M1 provides the mechanism
and the tests that prove it isolates tenants.
"""
import contextlib
import uuid
from typing import Iterator, Optional

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from App.Core.config import settings

engine = create_engine(settings.database_url, echo=settings.sql_echo, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def _apply_rls_context(
    session: Session,
    company_id: Optional[uuid.UUID],
    *,
    is_super_admin: bool = False,
    access_context: Optional[str] = None,
    auth_lookup: bool = False,
) -> None:
    """Emit SET LOCAL for the RLS GUCs. Must run inside an open transaction."""
    session.execute(
        text("SELECT set_config('app.current_company_id', :cid, true)"),
        {"cid": str(company_id) if company_id is not None else ""},
    )
    session.execute(
        text("SELECT set_config('app.is_super_admin', :v, true)"),
        {"v": "true" if is_super_admin else "false"},
    )
    session.execute(
        text("SELECT set_config('app.access_context', :v, true)"),
        {"v": access_context or ""},
    )
    session.execute(
        text("SELECT set_config('app.auth_lookup', :v, true)"),
        {"v": "true" if auth_lookup else "false"},
    )


@contextlib.contextmanager
def tenant_session(
    company_id: Optional[uuid.UUID],
    *,
    is_super_admin: bool = False,
    access_context: Optional[str] = None,
    auth_lookup: bool = False,
) -> Iterator[Session]:
    """Open a transaction with RLS context applied, commit on success.

    Usage:
        with tenant_session(company_id) as db:
            ...
    """
    session = SessionLocal()
    try:
        session.begin()
        _apply_rls_context(
            session,
            company_id,
            is_super_admin=is_super_admin,
            access_context=access_context,
            auth_lookup=auth_lookup,
        )
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
