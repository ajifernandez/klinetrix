from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory


def test_alembic_revision_graph_is_a_single_baseline():
    alembic_dir = Path(__file__).resolve().parents[1] / "alembic"
    config = Config()
    config.set_main_option("script_location", str(alembic_dir))
    script = ScriptDirectory.from_config(config)
    revisions = list(script.walk_revisions())

    assert len(script.get_heads()) == 1
    assert len(revisions) == 1
    assert revisions[0].revision == "schema_v1"
    assert revisions[0].down_revision is None