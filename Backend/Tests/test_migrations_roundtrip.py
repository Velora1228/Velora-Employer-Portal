"""Migrations must go up -> down -> up cleanly."""
import os

from alembic import command
from alembic.config import Config


def _cfg():
    ini = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "alembic.ini"))
    cfg = Config(ini)
    cfg.set_main_option(
        "script_location",
        os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "Alembic")),
    )
    return cfg


def test_downgrade_then_upgrade(migrate_engine, _migrated):
    cfg = _cfg()
    # _migrated already brought us to head; verify a full round-trip.
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
