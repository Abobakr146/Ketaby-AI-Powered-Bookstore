"""Minimal Backblaze B2 v2 client for the books bucket.

Uses only the standard library (no b2sdk dependency). Credentials come from
B2_KEY_ID, B2_APPLICATION_KEY and B2_BUCKET_NAME in apps/api/.env.
"""

import base64
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

AUTH_URL = "https://api.backblazeb2.com/b2api/v2/b2_authorize_account"


class B2Error(Exception):
    """Raised when configuration or a B2 API call fails."""


def _json_request(url, payload=None, token=None, basic=None, method=None):
    headers = {}
    if token:
        headers["Authorization"] = token
    if basic:
        encoded = base64.b64encode(f"{basic[0]}:{basic[1]}".encode("utf-8")).decode("ascii")
        headers["Authorization"] = f"Basic {encoded}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    if data is not None:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.load(response)
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise B2Error(f"B2 request to {url} failed: {exc}") from exc


class B2Client:
    def __init__(self, key_id=None, application_key=None, bucket_name=None):
        self.key_id = key_id or os.environ.get("B2_KEY_ID", "")
        self.application_key = application_key or os.environ.get("B2_APPLICATION_KEY", "")
        self.bucket_name = bucket_name or os.environ.get("B2_BUCKET_NAME", "")
        if not (self.key_id and self.application_key and self.bucket_name):
            raise B2Error(
                "Backblaze B2 credentials missing. Set B2_KEY_ID, "
                "B2_APPLICATION_KEY and B2_BUCKET_NAME in apps/api/.env."
            )
        self._auth = None
        self._auth_expires = 0
        self._download_token = None
        self._download_token_expires = 0

    def _session(self):
        if self._auth and time.time() < self._auth_expires:
            return self._auth
        info = _json_request(AUTH_URL, basic=(self.key_id, self.application_key))
        bucket_id = (info.get("allowed") or {}).get("bucketId")
        if not bucket_id:
            buckets = _json_request(
                info["apiUrl"] + "/b2api/v2/b2_list_buckets",
                payload={"accountId": info["accountId"]},
                token=info["authorizationToken"],
            )["buckets"]
            match = next((b for b in buckets if b["bucketName"] == self.bucket_name), None)
            if match is None:
                raise B2Error(f"B2 bucket {self.bucket_name!r} not found.")
            bucket_id = match["bucketId"]
        info["bucketId"] = bucket_id
        self._auth = info
        self._auth_expires = time.time() + 12 * 3600
        self._download_token = None
        return info

    def raw_url(self, file_name):
        """Bucket-relative download URL (still requires authorization)."""
        download_url = self._session()["downloadUrl"]
        quoted = urllib.parse.quote(file_name, safe="/")
        return f"{download_url}/file/{self.bucket_name}/{quoted}"

    def list_file_names(self):
        session = self._session()
        url = session["apiUrl"] + "/b2api/v2/b2_list_file_names"
        names = []
        start = None
        while True:
            payload = {"bucketId": session["bucketId"], "maxFileCount": 1000}
            if start:
                payload["startFileName"] = start
            page = _json_request(url, payload=payload, token=session["authorizationToken"])
            names.extend(f["fileName"] for f in page.get("files", []) if f.get("action") == "upload")
            start = page.get("nextFileName")
            if not start:
                break
        return names

    def _file_download_token(self):
        if self._download_token and time.time() < self._download_token_expires:
            return self._download_token
        session = self._session()
        result = _json_request(
            session["apiUrl"] + "/b2api/v2/b2_get_download_authorization",
            payload={
                "bucketId": session["bucketId"],
                "fileNamePrefix": "",
                "validDurationInSeconds": 3600,
            },
            token=session["authorizationToken"],
        )
        self._download_token = result["authorizationToken"]
        self._download_token_expires = time.time() + 3500
        return self._download_token

    def signed_url(self, file_name):
        """Browser-reachable URL with a short-lived download authorization token."""
        return f"{self.raw_url(file_name)}?Authorization={self._file_download_token()}"

    def open_download(self, file_name, headers=None):
        """Open a streaming read of a private bucket file."""
        request = urllib.request.Request(
            self.raw_url(file_name),
            headers={
                "Authorization": self._session()["authorizationToken"],
                **(headers or {}),
            },
        )
        try:
            return urllib.request.urlopen(request, timeout=60)
        except urllib.error.URLError as exc:
            raise B2Error(f"Could not download B2 file {file_name!r}: {exc}") from exc

    def read_file(self, file_name):
        with self.open_download(file_name) as response:
            return response.read()
