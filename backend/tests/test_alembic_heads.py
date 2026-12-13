from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory


def test_alembic_revision_graph_has_a_single_head():
    alembic_dir = Path(__file__).resolve().parents[1] / "alembic"
    config = Config()
    config.set_main_option("script_location", str(alembic_dir))

    assert len(ScriptDirectory.from_config(config).get_heads()) == 1