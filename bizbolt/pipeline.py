"""Run all cloud stages under the same project lock."""

import tempfile
from pathlib import Path

from bizbolt import publish, stages
from bizbolt.cloud import CloudConfig, pipeline_lock, run_command
from bizbolt.drive import drive_from_env, youtube_from_env


def main():
    config = CloudConfig.from_env()
    drive = drive_from_env()
    with pipeline_lock(drive.project_id), tempfile.TemporaryDirectory(prefix="bizbolt-") as temp:
        if not publish.check_run_state(drive):
            return
        work = Path(temp)
        for name in ("intro", "main", "final"):
            (work / name).mkdir()
        paths = {
            "intro": stages.render_intro(drive, work / "intro"),
            "main": stages.render_main(drive, work / "main"),
        }
        publish.run_pipeline(drive, youtube_from_env, config, work / "final", paths)


def cli():
    run_command(main)
