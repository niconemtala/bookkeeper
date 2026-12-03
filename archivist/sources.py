"""Where new documents come from. Every file is passed on, readable or not: the pipeline
parks what it can't read, so nothing disappears without a person seeing it.

    LocalInbox    a folder of PDFs (the demo, the eval, or a synced folder).
    DriveInbox    the Google Drive folder the Apps Script saves email PDFs into.
                  Needs `pip install google-api-python-client google-auth` and a service
                  account that the Drive folder is shared with (GOOGLE_SERVICE_ACCOUNT_JSON).
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from .formats import IGNORE


def _wanted(name: str) -> bool:
    n = Path(name.split("#")[0])
    return not n.name.startswith(".") and n.suffix.lower() not in IGNORE


class LocalInbox:
    def __init__(self, folder: str | Path):
        self.folder = Path(folder)

    def all_documents(self):
        for p in sorted(self.folder.rglob("*")):
            if p.is_file() and _wanted(p.name):
                yield str(p.relative_to(self.folder)), p

    def new_documents(self, index):
        seen = {r["source_name"] for r in index.all()}
        for name, p in self.all_documents():
            if name not in seen:
                yield name, p


class DriveInbox:
    """Files under a Drive folder (the Apps Script writes Email PDFs/<YYYY-MM>/)."""

    def __init__(self, folder_id: str | None = None):
        from google.oauth2 import service_account  # optional dependency
        from googleapiclient.discovery import build

        info = json.loads(os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"])
        creds = service_account.Credentials.from_service_account_info(
            info, scopes=["https://www.googleapis.com/auth/drive.readonly"])
        self.drive = build("drive", "v3", credentials=creds, cache_discovery=False)
        self.root = folder_id or os.environ["DRIVE_INBOX_FOLDER_ID"]
        self.tmp = Path(tempfile.mkdtemp(prefix="archivist-"))

    def _walk(self, folder_id, prefix=""):
        token = None
        while True:
            resp = self.drive.files().list(
                q=f"'{folder_id}' in parents and trashed = false",
                fields="nextPageToken, files(id, name, mimeType)", pageToken=token, pageSize=200).execute()
            for f in resp.get("files", []):
                if f["mimeType"] == "application/vnd.google-apps.folder":
                    yield from self._walk(f["id"], f"{prefix}{f['name']}/")
                elif not f["mimeType"].startswith("application/vnd.google-apps.") and _wanted(f["name"]):
                    yield f"{prefix}{f['name']}#{f['id']}", f["id"]
            token = resp.get("nextPageToken")
            if not token:
                return

    def _download(self, file_id: str, name: str) -> Path:
        data = self.drive.files().get_media(fileId=file_id).execute()
        path = self.tmp / file_id / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def all_documents(self):
        for name, fid in self._walk(self.root):
            yield name, self._download(fid, Path(name.split("#")[0]).name)

    def new_documents(self, index):
        seen = {r["source_name"] for r in index.all()}
        for name, fid in self._walk(self.root):
            if name not in seen:
                yield name, self._download(fid, Path(name.split("#")[0]).name)


def make_source(cfg: dict):
    if cfg["type"] == "local":
        return LocalInbox(cfg["folder"])
    if cfg["type"] == "drive":
        return DriveInbox(cfg.get("folder_id"))
    raise ValueError(f"unknown source type {cfg['type']!r}")
