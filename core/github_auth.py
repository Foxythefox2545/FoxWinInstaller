from __future__ import annotations

import base64
import io
import json
import time
import zipfile
import urllib.error
import urllib.parse
import urllib.request

from PySide6.QtCore import QThread, Signal


GITHUB_CLIENT_ID = "Ov23liIMjwouPyGi1Abp"
GITHUB_DEVICE_CODE_URL = "https://github.com/login/device/code"
GITHUB_ACCESS_TOKEN_URL = "https://github.com/login/oauth/access_token"
GITHUB_API_URL = "https://api.github.com"
GITHUB_SCOPES = "repo workflow"



class GitHubSession:
    """In-memory OAuth session with rotating refresh-token support."""
    def __init__(self, token_data: dict) -> None:
        import threading
        self.access_token = str(token_data.get("access_token") or "")
        self.refresh_token = token_data.get("refresh_token")
        self.expires_at = self._expiry(token_data.get("expires_in"))
        self.refresh_token_expires_at = self._expiry(token_data.get("refresh_token_expires_in"))
        self._lock = threading.RLock()
        if not self.access_token:
            raise ValueError("GitHub did not provide an access token.")

    @staticmethod
    def _expiry(value):
        try:
            return time.time() + max(0, int(value))
        except (TypeError, ValueError):
            return None

    def get_access_token(self) -> str:
        with self._lock:
            if not self.refresh_token:
                if self.expires_at is not None and self.expires_at <= time.time():
                    raise RuntimeError("The GitHub session expired and has no refresh token. Disconnect and reconnect GitHub.")
                return self.access_token
            if self.expires_at is None or self.expires_at > time.time() + 90:
                return self.access_token
            if self.refresh_token_expires_at is not None and self.refresh_token_expires_at <= time.time():
                raise RuntimeError("The GitHub refresh token expired. Disconnect and reconnect GitHub.")
            values = {"client_id": GITHUB_CLIENT_ID, "grant_type": "refresh_token", "refresh_token": self.refresh_token}
            request = urllib.request.Request(
                GITHUB_ACCESS_TOKEN_URL,
                data=urllib.parse.urlencode(values).encode("utf-8"),
                headers={"Accept":"application/json", "Content-Type":"application/x-www-form-urlencoded", "User-Agent":"FoxWin-Installer"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(request, timeout=20) as response:
                    data = json.loads(response.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                body = exc.read().decode("utf-8", errors="replace")
                try:
                    data = json.loads(body)
                except json.JSONDecodeError:
                    raise RuntimeError("GitHub token refresh failed (HTTP %s)." % exc.code) from exc
            except urllib.error.URLError as exc:
                raise RuntimeError("Could not refresh the GitHub session: %s" % exc.reason) from exc
            if data.get("error"):
                raise RuntimeError("GitHub could not refresh the session: %s. Disconnect and reconnect GitHub." % (data.get("error_description") or data["error"]))
            new_token = data.get("access_token")
            if not isinstance(new_token, str) or not new_token:
                raise RuntimeError("GitHub token refresh returned no access token. Disconnect and reconnect GitHub.")
            self.access_token = new_token
            self.refresh_token = data.get("refresh_token") or self.refresh_token
            self.expires_at = self._expiry(data.get("expires_in"))
            self.refresh_token_expires_at = self._expiry(data.get("refresh_token_expires_in")) or self.refresh_token_expires_at
            return self.access_token

class GitHubDeviceFlowWorker(QThread):
    device_code_ready = Signal(str, str, int)
    authenticated = Signal(str, object)
    failed = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self._cancel_requested = False

    def cancel(self) -> None:
        self._cancel_requested = True

    @staticmethod
    def _post_form(url: str, values: dict[str, str]) -> dict:
        data = urllib.parse.urlencode(values).encode("utf-8")
        request = urllib.request.Request(
            url,
            data=data,
            headers={
                "Accept": "application/json",
                "Content-Type": "application/x-www-form-urlencoded",
                "User-Agent": "FoxWin-Installer",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            try:
                return json.loads(body)
            except json.JSONDecodeError:
                raise RuntimeError(f"GitHub returned HTTP {exc.code}.") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Could not reach GitHub: {exc.reason}") from exc
        except (TimeoutError, json.JSONDecodeError) as exc:
            raise RuntimeError("GitHub returned an invalid response or the request timed out.") from exc

    @staticmethod
    def _get_user(access_token: str) -> str:
        request = urllib.request.Request(
            f"{GITHUB_API_URL}/user",
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {access_token}",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "FoxWin-Installer",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                user = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError) as exc:
            raise RuntimeError("GitHub sign-in succeeded, but FoxWin could not verify the account.") from exc
        login = user.get("login")
        if not isinstance(login, str) or not login:
            raise RuntimeError("GitHub did not return an account name.")
        return login

    def run(self) -> None:
        try:
            device = self._post_form(
                GITHUB_DEVICE_CODE_URL,
                {"client_id": GITHUB_CLIENT_ID, "scope": GITHUB_SCOPES},
            )
            if "error" in device:
                raise RuntimeError(device.get("error_description") or device["error"])
            required = ("device_code", "user_code", "verification_uri", "expires_in")
            if any(key not in device for key in required):
                raise RuntimeError("GitHub did not return the device authorization details.")

            device_code = str(device["device_code"])
            user_code = str(device["user_code"])
            verification_uri = str(device["verification_uri"])
            expires_in = int(device["expires_in"])
            interval = max(1, int(device.get("interval", 5)))
            self.device_code_ready.emit(user_code, verification_uri, expires_in)

            deadline = time.monotonic() + expires_in
            while not self._cancel_requested and time.monotonic() < deadline:
                time.sleep(interval)
                if self._cancel_requested:
                    return
                token_data = self._post_form(
                    GITHUB_ACCESS_TOKEN_URL,
                    {
                        "client_id": GITHUB_CLIENT_ID,
                        "device_code": device_code,
                        "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                    },
                )
                error = token_data.get("error")
                if error == "authorization_pending":
                    continue
                if error == "slow_down":
                    interval += 5
                    continue
                if error == "expired_token":
                    raise RuntimeError("The GitHub sign-in code expired. Please try again.")
                if error == "access_denied":
                    raise RuntimeError("GitHub sign-in was cancelled.")
                if error:
                    raise RuntimeError(token_data.get("error_description") or error)

                access_token = token_data.get("access_token")
                if not isinstance(access_token, str) or not access_token:
                    raise RuntimeError("GitHub did not return an access token.")
                login = self._get_user(access_token)
                self.authenticated.emit(login, {"access_token": access_token, "refresh_token": token_data.get("refresh_token"), "expires_in": token_data.get("expires_in"), "refresh_token_expires_in": token_data.get("refresh_token_expires_in")})
                return

            if not self._cancel_requested:
                raise RuntimeError("The GitHub sign-in code expired. Please try again.")
        except Exception as exc:
            if not self._cancel_requested:
                self.failed.emit(str(exc))



class GitHubRepositoryWorker(QThread):
    repositories_loaded = Signal(list)
    failed = Signal(str)

    def __init__(self, session: GitHubSession) -> None:
        super().__init__()
        self.session = session

    def run(self) -> None:
        request = urllib.request.Request(
            f"{GITHUB_API_URL}/user/repos?visibility=all&sort=updated&per_page=100",
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self.session.get_access_token()}",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "FoxWin-Installer",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=25) as response:
                payload = json.loads(response.read().decode("utf-8"))
            if not isinstance(payload, list):
                raise RuntimeError("GitHub returned an unexpected repository list.")
            repositories = []
            for item in payload:
                if not isinstance(item, dict):
                    continue
                full_name = item.get("full_name")
                if not isinstance(full_name, str) or not full_name:
                    continue
                repositories.append({
                    "full_name": full_name,
                    "name": str(item.get("name") or full_name),
                    "description": str(item.get("description") or ""),
                    "default_branch": str(item.get("default_branch") or "main"),
                    "html_url": str(item.get("html_url") or ""),
                    "permissions": item.get("permissions") if isinstance(item.get("permissions"), dict) else {},
                    "private": bool(item.get("private", False)),
                })
            self.repositories_loaded.emit(repositories)
        except urllib.error.HTTPError as exc:
            if exc.code == 401:
                self.failed.emit("GitHub rejected the session token. Please reconnect your account.")
            elif exc.code == 403:
                self.failed.emit("GitHub denied repository access. Check FoxWin's approved permissions.")
            else:
                self.failed.emit(f"GitHub repository request failed (HTTP {exc.code}).")
        except urllib.error.URLError as exc:
            self.failed.emit(f"Could not reach GitHub: {exc.reason}")
        except (TimeoutError, json.JSONDecodeError, RuntimeError) as exc:
            self.failed.emit(str(exc) or "Could not read the GitHub repository list.")


class GitHubCreateRepositoryWorker(QThread):
    repository_created = Signal(dict)
    failed = Signal(str)

    def __init__(self, session: GitHubSession, name: str, description: str = "") -> None:
        super().__init__()
        self.session = session
        self.name = name
        self.description = description

    def run(self) -> None:
        payload = json.dumps({
            "name": self.name,
            "description": self.description,
            "private": True,
            "auto_init": True,
        }).encode("utf-8")
        request = urllib.request.Request(
            f"{GITHUB_API_URL}/user/repos",
            data=payload,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self.session.get_access_token()}",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "FoxWin-Installer",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                item = json.loads(response.read().decode("utf-8"))
            if not isinstance(item, dict) or not item.get("full_name"):
                raise RuntimeError("GitHub created a response FoxWin could not understand.")
            self.repository_created.emit({
                "full_name": str(item["full_name"]),
                "name": str(item.get("name") or self.name),
                "description": str(item.get("description") or ""),
                "default_branch": str(item.get("default_branch") or "main"),
                "html_url": str(item.get("html_url") or ""),
                "private": bool(item.get("private", False)),
            })
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            try:
                error_data = json.loads(body)
                detail = str(error_data.get("message", "") or "")
                raw_errors = error_data.get("errors", [])
            except (json.JSONDecodeError, AttributeError):
                detail = ""
                raw_errors = []
            error_details = []
            if isinstance(raw_errors, list):
                for entry in raw_errors:
                    if isinstance(entry, dict):
                        parts = [
                            str(entry.get(key, "")).strip()
                            for key in ("resource", "field", "code", "message")
                            if entry.get(key)
                        ]
                        if parts:
                            error_details.append(": ".join(parts))
                    elif isinstance(entry, str) and entry.strip():
                        error_details.append(entry.strip())
            scopes = exc.headers.get("X-OAuth-Scopes", "") if exc.headers else ""
            accepted_scopes = exc.headers.get("X-Accepted-OAuth-Scopes", "") if exc.headers else ""
            explanation = detail or "GitHub did not provide an explanation."
            if exc.code == 401:
                message = f"GitHub rejected the sign-in token (HTTP 401). {explanation} Reconnect to GitHub and try again."
            elif exc.code == 403:
                message = f"GitHub denied private repository creation (HTTP 403). {explanation}"
            elif exc.code == 422:
                message = f"GitHub rejected the repository details (HTTP 422). {explanation}"
            else:
                message = f"GitHub repository creation failed (HTTP {exc.code}). {explanation}"
            if error_details:
                message += "\nValidation details: " + " | ".join(error_details)
            if scopes:
                message += f"\nApproved token permissions: {scopes}."
            if accepted_scopes:
                message += f"\nEndpoint-required permissions: {accepted_scopes}."
            self.failed.emit(message)
        except urllib.error.URLError as exc:
            self.failed.emit(f"Could not reach GitHub: {exc.reason}")
        except (TimeoutError, json.JSONDecodeError, RuntimeError) as exc:
            self.failed.emit(str(exc) or "Could not create the GitHub repository.")



ANDROID_APK_WORKFLOW = """name: Build Android APK

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - name: Check out repository
        uses: actions/checkout@v4
      - name: Set up Java 21
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
      - name: Set up Android SDK
        uses: android-actions/setup-android@v4
      - name: Install Android SDK components
        run: sdkmanager "platforms;android-35" "build-tools;35.0.0"
      - name: Reassemble Android project uploaded in chunks
        run: python .github/scripts/reassemble_android_upload.py
      - name: Extract Android project
        run: unzip -o sonic4-1_android.zip -d .
      - name: Set up Gradle 8.9
        uses: gradle/actions/setup-gradle@v4
        with:
          gradle-version: "8.9"
      - name: Build debug APK
        working-directory: sonic4-1_android
        run: gradle --no-daemon assembleDebug
      - name: Upload APK
        uses: actions/upload-artifact@v4
        with:
          name: FoxWin-Android-Debug-APK
          path: sonic4-1_android/app/build/outputs/apk/debug/*.apk
          if-no-files-found: error
          retention-days: 14
"""


class GitHubUploadAndroidProjectWorker(QThread):
    uploaded = Signal(dict)
    failed = Signal(str)

    def __init__(self, session: GitHubSession, repository: str, branch: str, project_folder: str) -> None:
        super().__init__()
        self.session = session
        self.repository = repository
        self.branch = branch
        self.project_folder = project_folder

    def run(self) -> None:
        stage = "validating the Android project folder"
        try:
            from pathlib import Path

            root = Path(self.project_folder).resolve()
            required = (
                root / "settings.gradle",
                root / "build.gradle",
                root / "app" / "build.gradle",
                root / "BUILDING.md",
            )
            missing = [
                str(path.relative_to(root))
                for path in required
                if not path.is_file()
            ]
            if missing:
                raise RuntimeError(
                    "This does not look like a FoxWin-generated Android project. Missing: "
                    + ", ".join(missing)
                )

            excluded = {".git", ".gradle", "build", ".idea", "__pycache__", ".pytest_cache"}
            memory_file = io.BytesIO()
            file_count = 0
            total_bytes = 0
            with zipfile.ZipFile(memory_file, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                for path in sorted(root.rglob("*")):
                    if not path.is_file() or path.is_symlink():
                        continue
                    relative = path.relative_to(root)
                    if any(part in excluded for part in relative.parts):
                        continue
                    if path.name.lower() == "local.properties" or path.suffix.lower() in {".keystore", ".jks"}:
                        continue
                    size = path.stat().st_size
                    if size > 20 * 1024 * 1024:
                        raise RuntimeError(f"File is too large to upload safely: {relative} ({size:,} bytes).")
                    total_bytes += size
                    if total_bytes > 60 * 1024 * 1024:
                        raise RuntimeError("The Android project exceeds FoxWin's 60 MB upload limit.")
                    archive.write(path, f"sonic4-1_android/{relative.as_posix()}")
                    file_count += 1

            if file_count == 0:
                raise RuntimeError("The Android project folder contains no uploadable files.")

            archive_bytes = memory_file.getvalue()
            if len(archive_bytes) > 90 * 1024 * 1024:
                raise RuntimeError("The compressed project exceeds GitHub's safe upload limit.")

            owner_repo = self.repository.split("/", 1)
            if len(owner_repo) != 2 or not all(owner_repo):
                raise RuntimeError("The selected GitHub repository name is invalid.")
            api_path = "/".join(urllib.parse.quote(part, safe="") for part in owner_repo)
            headers = {
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self.session.get_access_token()}",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "FoxWin-Installer",
                "Content-Type": "application/json",
            }

            stage = "installing the GitHub Actions workflow"
            # Install/update the workflow in the destination repository first.
            workflow_path = ".github/workflows/android-apk.yml"
            workflow_url = f"{GITHUB_API_URL}/repos/{api_path}/contents/{urllib.parse.quote(workflow_path, safe='/')}?ref={urllib.parse.quote(self.branch, safe='')}"
            workflow_sha = None
            get_request = urllib.request.Request(workflow_url, headers=headers)
            try:
                with urllib.request.urlopen(get_request, timeout=30) as response:
                    existing_workflow = json.loads(response.read().decode("utf-8"))
                    workflow_sha = existing_workflow.get("sha")
            except urllib.error.HTTPError as exc:
                if exc.code != 404:
                    raise

            workflow_put_url = f"{GITHUB_API_URL}/repos/{api_path}/contents/{urllib.parse.quote(workflow_path, safe='/')}"
            workflow_payload = {
                "message": "Add FoxWin Android APK build workflow",
                "content": base64.b64encode(ANDROID_APK_WORKFLOW.encode("utf-8")).decode("ascii"),
                "branch": self.branch,
            }
            if workflow_sha:
                workflow_payload["sha"] = workflow_sha
            workflow_request = urllib.request.Request(
                workflow_put_url,
                data=json.dumps(workflow_payload).encode("utf-8"),
                headers=headers,
                method="PUT",
            )
            with urllib.request.urlopen(workflow_request, timeout=45) as response:
                json.loads(response.read().decode("utf-8"))

            stage = "uploading Android project chunks"
            # Upload in small chunks so GitHub never receives a huge request.
            headers["Authorization"] = f"Bearer {self.session.get_access_token()}"
            chunk_size = 8 * 1024 * 1024
            chunk_count = (len(archive_bytes) + chunk_size - 1) // chunk_size
            upload_folder = "foxwin_android_upload"

            def put_repository_file(remote_path: str, raw_content: bytes, message: str) -> None:
                encoded_path = urllib.parse.quote(remote_path, safe="/")
                file_url = f"{GITHUB_API_URL}/repos/{api_path}/contents/{encoded_path}"
                current_sha = None
                check_url = file_url + "?ref=" + urllib.parse.quote(self.branch, safe="")
                check = urllib.request.Request(check_url, headers=headers)
                try:
                    with urllib.request.urlopen(check, timeout=30) as response:
                        current_sha = json.loads(response.read().decode("utf-8")).get("sha")
                except urllib.error.HTTPError as exc:
                    if exc.code != 404:
                        raise
                payload = {
                    "message": message,
                    "content": base64.b64encode(raw_content).decode("ascii"),
                    "branch": self.branch,
                }
                if current_sha:
                    payload["sha"] = current_sha
                put = urllib.request.Request(
                    file_url,
                    data=json.dumps(payload).encode("utf-8"),
                    headers=headers,
                    method="PUT",
                )
                with urllib.request.urlopen(put, timeout=90) as response:
                    response.read()

            for index in range(chunk_count):
                offset = index * chunk_size
                put_repository_file(
                    f"{upload_folder}/part-{index:04d}.bin",
                    archive_bytes[offset:offset + chunk_size],
                    f"Upload FoxWin Android project part {index + 1}/{chunk_count}",
                )

            stage = "uploading the project manifest"
            manifest = json.dumps({
                "chunk_count": chunk_count,
                "archive_bytes": len(archive_bytes),
                "file_count": file_count,
            }, indent=2).encode("utf-8")
            put_repository_file(
                f"{upload_folder}/manifest.json",
                manifest,
                "Update FoxWin Android project upload manifest",
            )

            stage = "starting the GitHub Actions APK build"
            dispatch_url = f"{GITHUB_API_URL}/repos/{api_path}/actions/workflows/android-apk.yml/dispatches"
            dispatch_request = urllib.request.Request(
                dispatch_url,
                data=json.dumps({"ref": self.branch}).encode("utf-8"),
                headers=headers,
                method="POST",
            )
            with urllib.request.urlopen(dispatch_request, timeout=45) as response:
                response.read()
            result = {}
            content = {}
            self.uploaded.emit({
                "repository": self.repository,
                "branch": self.branch,
                "file_count": file_count,
                "source_bytes": total_bytes,
                "archive_bytes": len(archive_bytes),
                "url": f"https://github.com/{self.repository}/actions",
            })
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            try:
                detail = str(json.loads(body).get("message", "") or "")
            except (json.JSONDecodeError, AttributeError):
                detail = ""
            if exc.code == 401:
                message = (
                    "GitHub rejected the current access token (HTTP 401). "
                    "FoxWin supports OAuth refresh tokens. Disconnect and reconnect GitHub "
                    "if this session was created by an older FoxWin version or GitHub revoked it."
                )
            elif exc.code == 403:
                message = "GitHub denied uploading to this repository. Check that your account has write access and FoxWin's repo permission is approved."
            elif exc.code == 404:
                message = "The selected repository or branch was not found."
            else:
                message = f"GitHub failed while {stage} (HTTP {exc.code})."
            if detail:
                message += "\nGitHub says: " + detail
            self.failed.emit(message)
        except (OSError, urllib.error.URLError, TimeoutError, zipfile.BadZipFile, RuntimeError, ValueError) as exc:
            self.failed.emit(str(exc) or "Could not upload the Android project.")
