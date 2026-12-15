"""Google API adapters for the optional cloud pipeline."""

import io
import json
import os
import re
from contextlib import closing, contextmanager

SCOPES = [
    "https://www.googleapis.com/auth/drive",
    "https://www.googleapis.com/auth/youtube.upload",
]
FOLDER_MIME = "application/vnd.google-apps.folder"
CHUNK_BYTES = 8 * 1024 * 1024
HTTP_TIMEOUT = 30
RETRIES = 2
TOKEN_URI = "https://oauth2.googleapis.com/token"


def _required(env, name):
    value = env.get(name)
    if not value:
        raise ValueError(f"Set the {name} environment variable")
    return value


def _credentials(env):
    from google.oauth2.credentials import Credentials

    try:
        client = json.loads(_required(env, "DRIVE_CREDENTIALS"))["installed"]
        token = json.loads(_required(env, "YOUTUBE_TOKEN"))
        refresh_token, client_id, secret = (
            token["refresh_token"],
            client["client_id"],
            client["client_secret"],
        )
        values = (refresh_token, client_id, secret)
        if not all(isinstance(value, str) and value for value in values):
            raise ValueError
    except (TypeError, KeyError, ValueError):
        raise ValueError(
            "Configure DRIVE_CREDENTIALS with Desktop OAuth client JSON, and "
            "YOUTUBE_TOKEN with authorized user JSON containing a refresh token"
        ) from None
    return Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri=TOKEN_URI,
        client_id=client_id,
        client_secret=secret,
        scopes=SCOPES,
    )


@contextmanager
def _service(api, version, env):
    import google_auth_httplib2
    import httplib2
    from googleapiclient.discovery import build

    transport = google_auth_httplib2.AuthorizedHttp(
        _credentials(env), http=httplib2.Http(timeout=HTTP_TIMEOUT)
    )
    with closing(transport):
        yield build(api, version, http=transport, cache_discovery=False, static_discovery=True)


def _quote(value):
    return value.replace("\\", "\\\\").replace("'", "\\'")


def finish_upload(request):
    """Resume the same upload on transient failures, with finite chunk attempts."""
    for _ in range(128):
        _, response = request.next_chunk(num_retries=RETRIES)
        if response is not None:
            return response
    raise RuntimeError("Upload exceeded the chunk limit")


class Drive:
    """Operations rooted at a Drive project or per-run folder."""

    def __init__(self, service_factory, root_id, *, project_id=None):
        self._service = service_factory
        self.root_id = root_id
        self.project_id = project_id or root_id

    def _query(self, query):
        files, page = [], None
        with self._service() as service:
            for _ in range(100):
                result = (
                    service.files()
                    .list(
                        q=query,
                        orderBy="modifiedTime desc,name",
                        pageSize=100,
                        pageToken=page,
                        fields="nextPageToken,files(id,name,mimeType,createdTime)",
                    )
                    .execute(num_retries=RETRIES)
                )
                files.extend(result.get("files", []))
                page = result.get("nextPageToken")
                if not page:
                    return files
        raise RuntimeError("Drive listing exceeded the page limit")

    def find(self, name, parent_id):
        return self._query(
            f"name='{_quote(name)}' and '{_quote(parent_id)}' in parents and trashed=false"
        )

    def folder_id(self, name, parent_id=None):
        matches = self._query(
            f"name='{_quote(name)}' and '{_quote(parent_id or self.root_id)}' in parents "
            f"and mimeType='{FOLDER_MIME}' and trashed=false"
        )
        if not matches:
            raise FileNotFoundError(f"Drive folder not found: {name}")
        if len(matches) > 1:
            raise ValueError(f"Drive has multiple folders named {name}. Rename the duplicates")
        return matches[0]["id"]

    def list_files(self, folder_id):
        return self._query(f"'{_quote(folder_id)}' in parents and trashed=false")

    def file_named(self, name, folder_id):
        matches = [item for item in self.find(name, folder_id) if item["mimeType"] != FOLDER_MIME]
        if not matches:
            raise FileNotFoundError(f"Drive file not found: {name}")
        return matches[0]

    def select_run(self, run_id):
        if not re.fullmatch(r"[A-Za-z0-9_-]{10,128}", run_id):
            raise ValueError("BIZBOLT_RUN_FOLDER_ID is not a valid Drive ID")
        with self._service() as service:
            folder = (
                service.files()
                .get(fileId=run_id, fields="name,parents,mimeType,trashed")
                .execute(num_retries=RETRIES)
            )
        if (
            self.root_id not in folder.get("parents", [])
            or folder.get("trashed")
            or folder.get("mimeType") != FOLDER_MIME
            or not re.fullmatch(r"bizbolt-run-[0-9]+", folder.get("name", ""))
        ):
            raise ValueError("The run folder must be a bizbolt-run folder under MAIN_FOLDER_ID")
        return Drive(self._service, run_id, project_id=self.root_id)

    def _download_to(self, file_id, handle, *, chunk_size=CHUNK_BYTES, chunks=128):
        from googleapiclient.http import MediaIoBaseDownload

        with self._service() as service:
            request = service.files().get_media(fileId=file_id)
            downloader = MediaIoBaseDownload(handle, request, chunksize=chunk_size)
            for _ in range(chunks):
                _, done = downloader.next_chunk(num_retries=RETRIES)
                if done:
                    return
        raise ValueError("Drive file exceeds the download size limit")

    def download(self, file_id, path):
        with open(path, "xb") as handle:
            self._download_to(file_id, handle)

    def read_text(self, file_id):
        buffer = io.BytesIO()
        self._download_to(file_id, buffer, chunk_size=1024 * 1024, chunks=1)
        return buffer.getvalue().decode("utf-8").strip()

    def trash(self, file_id):
        with self._service() as service:
            service.files().update(fileId=file_id, body={"trashed": True}, fields="id").execute(
                num_retries=RETRIES
            )

    def upload(self, path, name, parent_id, mime="video/mp4"):
        """Replace the contents of a matching file in place, or create one."""
        from googleapiclient.http import MediaIoBaseUpload

        matches = [item for item in self.find(name, parent_id) if item["mimeType"] != FOLDER_MIME]
        with self._service() as service, open(path, "rb") as handle:
            files = service.files()
            upload = MediaIoBaseUpload(handle, mimetype=mime, chunksize=CHUNK_BYTES, resumable=True)
            if matches:
                request = files.update(fileId=matches[0]["id"], media_body=upload, fields="id")
            else:
                file_id = files.generateIds(count=1).execute(num_retries=RETRIES)["ids"][0]
                body = {"id": file_id, "name": name, "parents": [parent_id]}
                request = files.create(body=body, media_body=upload, fields="id")
            return finish_upload(request)["id"]


def drive_from_env(env=None):
    env = os.environ if env is None else env
    root = Drive(lambda: _service("drive", "v3", env), _required(env, "MAIN_FOLDER_ID"))
    run_id = env.get("BIZBOLT_RUN_FOLDER_ID")
    return root.select_run(run_id) if run_id else root


def youtube_from_env(env=None):
    return _service("youtube", "v3", os.environ if env is None else env)
