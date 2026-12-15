"""Cloud settings, logging and local mutual exclusion for the pipeline."""

import hashlib
import logging
import os
import tempfile
from collections.abc import Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

LOG = logging.getLogger(__name__)


@dataclass(frozen=True)
class CloudConfig:
    privacy: str = "private"
    cleanup: bool = False
    whisper_model: str = "medium"
    language: str | None = "en"
    made_for_kids: bool = False
    webhook: str = field(default="", repr=False)

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None):
        from urllib.parse import urlsplit

        env = os.environ if env is None else env
        privacy = env.get("YOUTUBE_PRIVACY") or "private"
        cleanup = (env.get("BIZBOLT_CLEANUP") or "false").strip().lower()
        if privacy not in {"private", "unlisted", "public"}:
            raise ValueError("YOUTUBE_PRIVACY must be private, unlisted or public")
        if cleanup not in {"true", "false"}:
            raise ValueError("BIZBOLT_CLEANUP must be true or false")
        kids = (env.get("YOUTUBE_MADE_FOR_KIDS") or "false").strip().lower()
        if kids not in {"true", "false"}:
            raise ValueError("YOUTUBE_MADE_FOR_KIDS must be true or false")
        webhook = env.get("N8N_CLEANUP_WEBHOOK", "")
        if webhook:
            try:
                parsed = urlsplit(webhook)
                if parsed.scheme != "https" or not parsed.hostname or parsed.username:
                    raise ValueError
            except ValueError:
                raise ValueError(
                    "N8N_CLEANUP_WEBHOOK must be an HTTPS URL without userinfo"
                ) from None
        language = env.get("WHISPER_LANGUAGE") or "en"
        return cls(
            privacy=privacy,
            cleanup=cleanup == "true",
            whisper_model=env.get("WHISPER_MODEL") or "medium",
            language=None if language == "auto" else language,
            made_for_kids=kids == "true",
            webhook=webhook,
        )


@contextmanager
def pipeline_lock(project_id, directory=None):
    """Use an OS-backed lock shared by workers on this host."""
    from filelock import FileLock, Timeout

    folder = Path(
        directory
        or os.environ.get("BIZBOLT_LOCK_DIR")
        or Path(tempfile.gettempdir()) / "bizbolt-pipeline-locks"
    )
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    if directory is None and not os.environ.get("BIZBOLT_LOCK_DIR"):
        if folder.is_symlink() or (
            hasattr(os, "getuid")
            and (folder.stat().st_uid != os.getuid() or folder.stat().st_mode & 0o077)
        ):
            raise RuntimeError("Set BIZBOLT_LOCK_DIR to a private directory owned by the runner")
    name = hashlib.sha256(project_id.encode()).hexdigest()
    lock = FileLock(folder / f"{name}.lock", timeout=0)
    try:
        lock.acquire()
    except Timeout:
        raise RuntimeError("Another BizBolt pipeline is active for this Drive project") from None
    try:
        yield
    finally:
        lock.release()


def run_command(task):
    """Give cloud CLI failures a useful error without logging service URLs or JSON."""
    try:
        from google.auth.exceptions import GoogleAuthError
        from googleapiclient.errors import HttpError
    except ImportError:
        raise SystemExit("Install the cloud and whisper extras to run the cloud pipeline") from None

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        task()
    except GoogleAuthError:
        LOG.error("Google authentication failed. Refresh the OAuth credentials and check scopes")
        raise SystemExit(1) from None
    except HttpError as error:
        LOG.error(
            "Google API request failed (HTTP %s). Check permissions and quota", error.resp.status
        )
        raise SystemExit(1) from None
    except (OSError, RuntimeError, ValueError) as error:
        LOG.error("%s", error)
        raise SystemExit(1) from None
