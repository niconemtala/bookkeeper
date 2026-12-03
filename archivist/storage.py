"""Where filed documents live. Code moves the bytes; the model never touches them.

    LocalFolder   a folder on disk. Used by the demo, the tests and the eval.
    OneDrive      a OneDrive or SharePoint document library through Microsoft Graph.
                  Runs anywhere with network access: no synced laptop needed.

Every write is verified by reading the file back and comparing its SHA-256.
Nothing is ever overwritten or deleted.
"""
from __future__ import annotations

import hashlib
import json
import os
import urllib.parse
import urllib.request
from pathlib import Path

from .formats import media_type


class StorageError(Exception):
    pass


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class LocalFolder:
    kind = "local"

    def __init__(self, root: str | Path):
        self.root = Path(root)

    def _path(self, folder: str, name: str) -> Path:
        p = (self.root / folder / name).resolve()
        if self.root.resolve() not in p.parents:
            raise StorageError(f"refusing to write outside the store: {folder}{name}")
        return p

    def exists(self, folder: str, name: str) -> bool:
        return self._path(folder, name).exists()

    def put(self, folder: str, name: str, data: bytes) -> str:
        p = self._path(folder, name)
        if p.exists():
            raise StorageError(f"{folder}{name} already exists; not overwriting")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        if _sha(p.read_bytes()) != _sha(data):
            raise StorageError(f"read-back of {folder}{name} does not match what was written")
        return f"{folder}{name}"

    def get(self, location: str) -> bytes:
        return (self.root / location).read_bytes()

    def move(self, location: str, folder: str, name: str) -> str:
        src, dst = self.root / location, self._path(folder, name)
        if dst.exists():
            raise StorageError(f"{folder}{name} already exists; not overwriting")
        dst.parent.mkdir(parents=True, exist_ok=True)
        data = src.read_bytes()
        src.rename(dst)
        if _sha(dst.read_bytes()) != _sha(data):
            raise StorageError("moved file does not match the original")
        return f"{folder}{name}"


    # The index itself: the one file that is replaced on every run.
    def get_state(self, path: str) -> bytes | None:
        p = self.root / path
        return p.read_bytes() if p.exists() else None

    def put_state(self, path: str, data: bytes) -> None:
        p = self.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)


class OneDrive:
    """A OneDrive / SharePoint drive through Microsoft Graph, with an app registration.

    Environment: MS_TENANT_ID, MS_CLIENT_ID, MS_CLIENT_SECRET, MS_DRIVE_ID.
    The app needs the Files.ReadWrite.All (or Sites.Selected) application permission.
    See docs/onedrive-setup.md.
    """

    kind = "onedrive"
    GRAPH = "https://graph.microsoft.com/v1.0"
    SIMPLE_LIMIT = 4 * 1024 * 1024

    def __init__(self, drive_id: str | None = None, http=None):
        self.drive = drive_id or os.environ["MS_DRIVE_ID"]
        self.http = http or _urllib_http
        self._token = None

    # --- auth ------------------------------------------------------------------
    def token(self) -> str:
        if self._token is None:
            tenant = os.environ["MS_TENANT_ID"]
            body = urllib.parse.urlencode({
                "client_id": os.environ["MS_CLIENT_ID"], "client_secret": os.environ["MS_CLIENT_SECRET"],
                "scope": "https://graph.microsoft.com/.default", "grant_type": "client_credentials"}).encode()
            status, data = self.http("POST", f"https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token",
                                     {"Content-Type": "application/x-www-form-urlencoded"}, body)
            if status != 200:
                raise StorageError(f"Microsoft sign-in failed ({status})")
            self._token = json.loads(data)["access_token"]
        return self._token

    def _call(self, method, url, body=None, ctype="application/json", ok=(200, 201)):
        headers = {"Authorization": f"Bearer {self.token()}"}
        if body is not None:
            headers["Content-Type"] = ctype
        status, data = self.http(method, url, headers, body)
        if status not in ok:
            raise StorageError(f"Graph {method} {url} -> {status}: {data[:300]!r}")
        return status, data

    def _item(self, path: str) -> str:
        return f"{self.GRAPH}/drives/{self.drive}/root:/{urllib.parse.quote(path.strip('/'))}:"

    # --- the interface -----------------------------------------------------------
    def exists(self, folder: str, name: str) -> bool:
        headers = {"Authorization": f"Bearer {self.token()}"}
        status, _ = self.http("GET", self._item(folder + name), headers, None)
        return status == 200

    def put(self, folder: str, name: str, data: bytes) -> str:
        path = folder + name
        if self.exists(folder, name):
            raise StorageError(f"{path} already exists; not overwriting")
        if len(data) <= self.SIMPLE_LIMIT:
            self._call("PUT", self._item(path) + "/content?@microsoft.graph.conflictBehavior=fail", data,
                       media_type(Path(name)))
        else:
            _, s = self._call("POST", self._item(path) + "/createUploadSession",
                              json.dumps({"item": {"@microsoft.graph.conflictBehavior": "fail"}}).encode())
            url, chunk = json.loads(s)["uploadUrl"], 5 * 320 * 1024
            for start in range(0, len(data), chunk):
                part = data[start:start + chunk]
                status, _ = self.http("PUT", url, {
                    "Content-Range": f"bytes {start}-{start + len(part) - 1}/{len(data)}"}, part)
                if status not in (200, 201, 202):
                    raise StorageError(f"upload chunk at {start} failed ({status})")
        if _sha(self.get(path)) != _sha(data):
            raise StorageError(f"read-back of {path} does not match what was written")
        return path

    def get(self, location: str) -> bytes:
        return self._call("GET", self._item(location) + "/content")[1]

    def move(self, location: str, folder: str, name: str) -> str:
        if self.exists(folder, name):
            raise StorageError(f"{folder}{name} already exists; not overwriting")
        _, parent = self._call("GET", self._item(folder))
        body = {"parentReference": {"id": json.loads(parent)["id"]}, "name": name}
        self._call("PATCH", self._item(location), json.dumps(body).encode())
        return folder + name

    # The index itself: the one file that is replaced on every run.
    def get_state(self, path: str) -> bytes | None:
        headers = {"Authorization": f"Bearer {self.token()}"}
        status, data = self.http("GET", self._item(path) + "/content", headers, None)
        return data if status == 200 else None

    def put_state(self, path: str, data: bytes) -> None:
        self._call("PUT", self._item(path) + "/content?@microsoft.graph.conflictBehavior=replace", data,
                   "application/octet-stream")
        if _sha(self.get(path)) != _sha(data):
            raise StorageError(f"read-back of {path} does not match what was written")


def _urllib_http(method, url, headers, body):
    req = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def make_storage(cfg: dict):
    if cfg["type"] == "local":
        return LocalFolder(cfg["root"])
    if cfg["type"] == "onedrive":
        return OneDrive(cfg.get("drive_id"))
    raise ValueError(f"unknown storage type {cfg['type']!r}")
