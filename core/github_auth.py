from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request

from PySide6.QtCore import QThread, Signal


GITHUB_CLIENT_ID = "Ov23liIMjwouPyGi1Abp"
GITHUB_DEVICE_CODE_URL = "https://github.com/login/device/code"
GITHUB_ACCESS_TOKEN_URL = "https://github.com/login/oauth/access_token"
GITHUB_API_URL = "https://api.github.com"
GITHUB_SCOPES = "repo workflow"


class GitHubDeviceFlowWorker(QThread):
    device_code_ready = Signal(str, str, int)
    authenticated = Signal(str, str)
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
                self.authenticated.emit(login, access_token)
                return

            if not self._cancel_requested:
                raise RuntimeError("The GitHub sign-in code expired. Please try again.")
        except Exception as exc:
            if not self._cancel_requested:
                self.failed.emit(str(exc))



class GitHubRepositoryWorker(QThread):
    repositories_loaded = Signal(list)
    failed = Signal(str)

    def __init__(self, access_token: str) -> None:
        super().__init__()
        self.access_token = access_token

    def run(self) -> None:
        request = urllib.request.Request(
            f"{GITHUB_API_URL}/user/repos?visibility=all&sort=updated&per_page=100",
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self.access_token}",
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

    def __init__(self, access_token: str, name: str, description: str = "") -> None:
        super().__init__()
        self.access_token = access_token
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
                "Authorization": f"Bearer {self.access_token}",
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
