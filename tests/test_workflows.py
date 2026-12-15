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


def test_run_folders_and_privileged_workflow_edges():
    workflows = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in WORKFLOWS}
    for workflow in workflows.values():
        names = {n["name"] for n in workflow["nodes"]}
        assert not workflow["active"]
        for source, links in workflow["connections"].items():
            assert source in names
            for groups in links.values():
                assert all(link["node"] in names for group in groups for link in group)
    entry = workflows["youtube-automation"]
    tg = entry["connections"]["Telegram Trigger"]["main"][0][0]["node"]
    assert tg == "Authorize Telegram"
    assert {"Create run folder", "Dispatch once"}.issubset({n["name"] for n in entry["nodes"]})
    cleanup = workflows["drive-cleanup"]
    assert not any(n["type"].endswith("googleDriveTrigger") for n in cleanup["nodes"])
    assert any(
        "const enableLegacyCleanup = false" in n["parameters"].get("jsCode", "")
        for n in cleanup["nodes"]
    )


def test_tts_runs_with_private_temporaries_and_argv_lists():
    for path in WORKFLOWS:
        data = json.loads(path.read_text(encoding="utf-8"))
        for node in data["nodes"]:
            source = node["parameters"].get("jsCode", "")
            if "edge-tts" in source:
                assert "mkdtempSync" in source
                assert "execFileSync('edge-tts', [" in source
                assert "timeout:" in source
                assert "finally" in source


def test_agents_with_output_parsers_have_a_parser_connection():
    for path in WORKFLOWS:
        workflow = json.loads(path.read_text(encoding="utf-8"))
        wired = {
            target["node"]
            for links in workflow["connections"].values()
            for group in links.get("ai_outputParser", [])
            for target in group
        }
        for node in workflow["nodes"]:
            if node["parameters"].get("hasOutputParser"):
                assert node["name"] in wired, path.name
