from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePosixPath
from zipfile import ZipFile

from .package_inspector import PackageInspectionError


@dataclass(frozen=True)
class AnalysisReport:
    platform: str
    framework: str
    binary_files: tuple[str, ...]
    ui_files: tuple[str, ...]
    resource_files: tuple[str, ...]
    dependency_files: tuple[str, ...]
    notable_files: tuple[str, ...]
    warnings: tuple[str, ...]
    total_uncompressed_bytes: int


class PackageAnalyzer:
    """Classify package contents to help plan a manual Android port."""

    BINARY_SUFFIXES = {".dll", ".exe", ".winmd", ".so", ".dylib"}
    UI_SUFFIXES = {".xaml", ".html", ".htm"}
    RESOURCE_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".svg", ".resx", ".resources", ".pri"}
    DEPENDENCY_NAMES = {
        "microsoft.vclibs", "microsoft.net.native", "microsoft.winjs",
        "microsoft.ui.xaml", "frameworklist.xml",
    }

    def analyze(self, package_path: str) -> AnalysisReport:
        try:
            with ZipFile(package_path, "r") as archive:
                infos = [info for info in archive.infolist() if not info.is_dir()]
                names = [info.filename for info in infos]
        except (OSError, ValueError) as exc:
            raise PackageInspectionError(f"Cannot open package for analysis: {exc}") from exc
        except Exception as exc:
            # BadZipFile and related archive errors are surfaced as a readable package error.
            raise PackageInspectionError(f"Cannot read package archive: {exc}") from exc

        lower_names = [name.lower() for name in names]
        suffixes = [PurePosixPath(name).suffix.lower() for name in names]

        binaries = tuple(name for name, suffix in zip(names, suffixes) if suffix in self.BINARY_SUFFIXES)
        ui_files = tuple(name for name, suffix in zip(names, suffixes) if suffix in self.UI_SUFFIXES)
        resources = tuple(name for name, suffix in zip(names, suffixes) if suffix in self.RESOURCE_SUFFIXES)
        dependencies = tuple(
            name for name, lower in zip(names, lower_names)
            if any(token in lower for token in self.DEPENDENCY_NAMES)
            or lower.endswith((".deps.json", ".config"))
        )

        notable_tokens = (
            "wmappmanifest.xml", "appxmanifest.xml", "package.appxmanifest",
            "backgroundtasks", "capabilities", "appxblockmap.xml",
        )
        notable = tuple(
            name for name, lower in zip(names, lower_names)
            if any(token in lower for token in notable_tokens)
        )

        if any(name.endswith("wmappmanifest.xml") for name in lower_names):
            platform = "Windows Phone 7/8/8.1 family (XAP-style package)"
            framework = self._xap_framework(lower_names, binaries)
        elif any(name.endswith("appxmanifest.xml") for name in lower_names):
            platform = "Windows 10/11 app package family (APPX/MSIX)"
            framework = self._appx_framework(lower_names, binaries, ui_files)
        else:
            platform = "Unknown Windows package layout"
            framework = "Unknown — manifest not identified"

        warnings = []
        if binaries:
            warnings.append(
                "Compiled Windows binaries were found. Android cannot run these directly; "
                "their app logic may need to be rewritten or ported from source."
            )
        else:
            warnings.append("No common executable or assembly files were detected.")
        if not ui_files:
            warnings.append("No XAML or web UI files were detected in the archive.")
        if dependencies:
            warnings.append("Review listed dependencies; Windows framework libraries are not Android libraries.")
        if framework.startswith("Silverlight"):
            warnings.append("Silverlight UI and APIs need an Android-side redesign or reimplementation.")
        if framework.startswith("UWP"):
            warnings.append("UWP/WinUI APIs are Windows-specific and need compatible Android replacements.")

        total_size = sum(info.file_size for info in infos)
        return AnalysisReport(
            platform=platform,
            framework=framework,
            binary_files=binaries,
            ui_files=ui_files,
            resource_files=resources,
            dependency_files=dependencies,
            notable_files=notable,
            warnings=tuple(warnings),
            total_uncompressed_bytes=total_size,
        )

    @staticmethod
    def _xap_framework(names: list[str], binaries: tuple[str, ...]) -> str:
        joined = " ".join(names).lower()
        if "microsoft.xna.framework" in joined or any("xna" in item.lower() for item in binaries):
            return "Silverlight/XNA (XNA indicators found)"
        return "Silverlight (likely XAP application model)"

    @staticmethod
    def _appx_framework(names: list[str], binaries: tuple[str, ...], ui_files: tuple[str, ...]) -> str:
        joined = " ".join(names).lower()
        if "microsoft.ui.xaml" in joined or "microsoft.windowsappsdk" in joined:
            return "WinUI / Windows App SDK indicators"
        if "microsoft.winjs" in joined or any(item.lower().endswith((".html", ".js")) for item in names):
            return "Windows app with web/WinJS indicators"
        if any(item.lower().endswith(".winmd") for item in binaries):
            return "UWP / Windows Runtime component indicators"
        if ui_files:
            return "UWP / XAML-based app (likely)"
        return "APPX/MSIX app — framework not conclusively identified"
