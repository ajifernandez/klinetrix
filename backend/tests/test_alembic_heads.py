from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory


def test_alembic_revision_graph_uses_schema_v1_as_single_baseline():
    alembic_dir = Path(__file__).resolve().parents[1] / "alembic"
    config = Config()
    config.set_main_option("script_location", str(alembic_dir))
    script = ScriptDirectory.from_config(config)
    revisions = {revision.revision: revision for revision in script.walk_revisions()}

    assert set(script.get_bases()) == {"schema_v1"}
    assert len(script.get_heads()) == 1
    assert revisions["schema_v1"].down_revision is None