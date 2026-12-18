from __future__ import annotations

from dataclasses import dataclass
from zipfile import ZipFile

from .package_inspector import PackageInspectionError


@dataclass(frozen=True)
class CompatibilityFinding:
    area: str
    evidence: str
    Android_direction: str
    effort: str
    confidence: str


@dataclass(frozen=True)
class CompatibilityReport:
    findings: tuple[CompatibilityFinding, ...]
    general_note: str


class CompatibilityAdvisor:
    """Suggest likely Android-side replacements from package names and text metadata.

    This is heuristic guidance, not a binary decompiler or automatic source converter.
    """

    RULES = (
        ("User interface", ("xaml", "silverlight", "microsoft.ui.xaml", "winjs"),
         "Rebuild the screens using Qt Quick/QML or PySide6 Widgets; a native Android rewrite could use Jetpack Compose or Android Views.",
         "High", "Medium"),
        ("Local storage", ("isolatedstorage", "windows.storage", "applicationdata", "localsettings"),
         "Use app-private storage and SQLite. In a Qt/Python port, start with QStandardPaths and Python sqlite3.",
         "Medium", "Low"),
        ("Networking", ("system.net.http", "httpclient", "webclient", "windows.web.http"),
         "Reimplement requests with Qt Network or a maintained Python HTTP client; a native Android app can use its platform networking stack.",
         "Medium", "Low"),
        ("Media and camera", ("mediaelement", "mediacapture", "windows.media", "xna.framework.media"),
         "Rebuild media features with Android-compatible media and camera APIs, or evaluate Qt Multimedia where supported.",
         "High", "Low"),
        ("Location and sensors", ("windows.devices.sensors", "windows.devices.geolocation", "geolocator", "accelerometer"),
         "Use Android location and sensor APIs and request runtime permissions only when the feature needs them.",
         "High", "Low"),
        ("Background work and notifications", ("backgroundtask", "pushnotification", "toastnotification", "scheduledtask"),
         "Redesign around Android notifications and WorkManager. Background execution limits mean behavior may need to change.",
         "High", "Low"),
        ("Graphics and games", ("microsoft.xna", "xna.framework", "directx", "sharpdx"),
         "Treat game logic, rendering, input, and audio as a game-engine port. Evaluate Godot, Unity, or another Android-capable engine; assets may be reusable after review.",
         "Very high", "Medium"),
        ("Windows runtime / native APIs", ("windows.winmd", "windows.foundation", "windows.ui", "winrt", "microsoft.win32"),
         "Replace Windows Runtime and desktop APIs with Android or cross-platform equivalents. There is no direct Android runtime compatibility layer.",
         "Very high", "Medium"),
    )

    TEXT_SUFFIXES = {".xml", ".config", ".json", ".txt", ".xaml", ".html", ".htm", ".js", ".csproj"}

    def analyze(self, package_path: str) -> CompatibilityReport:
        try:
            with ZipFile(package_path, "r") as archive:
                names = [item.filename.lower() for item in archive.infolist() if not item.is_dir()]
                searchable = list(names)
                for info in archive.infolist():
                    if info.is_dir() or len(searchable) > 2000:
                        continue
                    suffix = info.filename.lower().rsplit(".", 1)[-1] if "." in info.filename else ""
                    if "." + suffix not in self.TEXT_SUFFIXES or info.file_size > 1_000_000:
                        continue
                    try:
                        searchable.append(archive.read(info).decode("utf-8", errors="ignore").lower())
                    except (OSError, RuntimeError, ValueError):
                        continue
        except Exception as exc:
            raise PackageInspectionError(f"Cannot create compatibility report: {exc}") from exc

        corpus = "\n".join(searchable)
        findings = []
        for area, markers, direction, effort, confidence in self.RULES:
            matched = [marker for marker in markers if marker in corpus]
            if matched:
                findings.append(CompatibilityFinding(
                    area=area,
                    evidence=", ".join(matched[:5]),
                    Android_direction=direction,
                    effort=effort,
                    confidence=confidence,
                ))

        if not findings:
            findings.append(CompatibilityFinding(
                area="No recognizable API indicators",
                evidence="No supported API or framework markers found in filenames or readable metadata.",
                Android_direction="Review the original source code and app behavior manually before selecting an Android implementation.",
                effort="Unknown",
                confidence="Low",
            ))

        return CompatibilityReport(
            findings=tuple(findings),
            general_note=(
                "Recommendations are heuristic. FoxWin does not decompile Windows binaries, "
                "translate source code, or guarantee that an app can be ported. Confirm every "
                "feature against the original source and test the Android rebuild."
            ),
        )
