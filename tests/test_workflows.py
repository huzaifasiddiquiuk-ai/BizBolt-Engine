"""Guard the exported n8n workflows against committed private values."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = sorted((ROOT / "n8n" / "workflows").glob("*.json"))
DRIVE_ID = re.compile(r"(?<![\w-])1[A-Za-z0-9_-]{32}(?![\w-])")


def test_workflows_are_valid_and_sanitised():
    assert len(WORKFLOWS) == 5
    for path in WORKFLOWS:
        text = path.read_text(encoding="utf-8")
        data = json.loads(text)
        assert data["nodes"], path.name
        assert not DRIVE_ID.search(text), f"Drive ID committed in {path.name}"
        assert not data.get("pinData"), path.name
        assert "instanceId" not in data.get("meta", {}), path.name


def test_text_to_speech_never_puts_script_text_in_a_shell_command():
    for path in WORKFLOWS:
        assert "--text " not in path.read_text(encoding="utf-8"), path.name
