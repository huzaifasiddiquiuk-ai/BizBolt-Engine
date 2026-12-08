"""Google Drive and YouTube access."""

import io
import json
import os
import time

SCOPES = [
    "https://www.googleapis.com/auth/drive",
    "https://www.googleapis.com/auth/youtube.upload",
]
FOLDER_MIME = "application/vnd.google-apps.folder"


def _credentials():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    client = json.loads(os.environ["DRIVE_CREDENTIALS"])["installed"]
    token = json.loads(os.environ["YOUTUBE_TOKEN"])
    creds = Credentials(
        token=token.get("token"),
        refresh_token=token.get("refresh_token"),
        token_uri=client["token_uri"],
        client_id=client["client_id"],
        client_secret=client["client_secret"],
        scopes=SCOPES,
    )
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return creds


def _build(api, version):
    from googleapiclient.discovery import build

    return build(api, version, credentials=_credentials())


def _quote(value):
    """Escape a value for use inside a Drive query string."""
    return value.replace("\\", "\\\\").replace("'", "\\'")


class Drive:
    """Small wrapper around the Drive API, rooted at one project folder.

    A new API client is created for every operation. Renders take long enough
    that a reused connection can be dropped between calls.
    """

    def __init__(self, service_factory, root_id):
        self._service = service_factory
        self.root_id = root_id

    def _query(self, query):
        files, page = [], None
        while True:
            result = self._service().files().list(
                q=query,
                orderBy="name",
                pageToken=page,
                fields="nextPageToken, files(id, name, createdTime)",
            ).execute()
            files.extend(result.get("files", []))
            page = result.get("nextPageToken")
            if not page:
                return files

    def find(self, name, parent_id):
        return self._query(
            f"name='{_quote(name)}' and '{parent_id}' in parents and trashed=false"
        )

    def folder_id(self, name, parent_id=None):
        matches = self._query(
            f"name='{_quote(name)}' and '{parent_id or self.root_id}' in parents "
            f"and mimeType='{FOLDER_MIME}' and trashed=false"
        )
        if not matches:
            raise FileNotFoundError(f"Drive folder not found: {name}")
        return matches[0]["id"]

    def list_files(self, folder_id):
        return self._query(f"'{folder_id}' in parents and trashed=false")

    def file_named(self, name, folder_id):
        matches = self.find(name, folder_id)
        if not matches:
            raise FileNotFoundError(f"Drive file not found: {name}")
        return matches[0]

    def _download_to(self, file_id, handle):
        from googleapiclient.http import MediaIoBaseDownload

        request = self._service().files().get_media(fileId=file_id)
        downloader = MediaIoBaseDownload(handle, request)
        done = False
        while not done:
            _, done = downloader.next_chunk()

    def download(self, file_id, path):
        with open(path, "wb") as handle:
            self._download_to(file_id, handle)

    def read_text(self, file_id):
        buffer = io.BytesIO()
        self._download_to(file_id, buffer)
        return buffer.getvalue().decode("utf-8").strip()

    def delete(self, file_id):
        self._service().files().delete(fileId=file_id).execute()

    def clear(self, folder_id):
        """Permanently delete everything inside a folder."""
        for item in self.list_files(folder_id):
            self.delete(item["id"])
            print(f"   Deleted: {item['name']}")

    def create_empty(self, name, parent_id):
        body = {"name": name, "parents": [parent_id]}
        return self._service().files().create(body=body, fields="id").execute()["id"]

    def upload(self, path, name, parent_id, mime="video/mp4", attempts=3, delay=5):
        """Upload a file, replacing any file with the same name."""
        from googleapiclient.http import MediaFileUpload

        for attempt in range(1, attempts + 1):
            try:
                for old in self.find(name, parent_id):
                    self.delete(old["id"])
                media = MediaFileUpload(path, mimetype=mime, resumable=True)
                body = {"name": name, "parents": [parent_id]}
                request = self._service().files().create(
                    body=body, media_body=media, fields="id"
                )
                uploaded = request.execute()
                print(f"   Uploaded: {name}")
                return uploaded["id"]
            except Exception as error:
                if attempt == attempts:
                    raise RuntimeError(f"Upload of {name} failed: {error}") from error
                print(f"   Attempt {attempt} failed, retrying: {error}")
                time.sleep(delay)


def drive_from_env():
    return Drive(lambda: _build("drive", "v3"), os.environ["MAIN_FOLDER_ID"])


def youtube_from_env():
    return _build("youtube", "v3")
