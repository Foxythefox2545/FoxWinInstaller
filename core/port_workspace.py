from __future__ import annotations

import json
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

from .analyzer import PackageAnalyzer
from .compatibility import CompatibilityAdvisor
from .package_inspector import PackageInspectionError, PackageInspector


class PortWorkspaceBuilder:
    """Create a safe starter workspace and copy only selected static assets."""

    ASSET_SUFFIXES = {
        ".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg",
        ".ttf", ".otf", ".woff", ".woff2",
        ".wav", ".mp3", ".ogg", ".mp4", ".webm",
    }
    MAX_FILES = 500
    MAX_FILE_BYTES = 15 * 1024 * 1024
    MAX_TOTAL_BYTES = 100 * 1024 * 1024

    def build(self, package_path: str | Path, destination: str | Path) -> Path:
        source = Path(package_path)
        target = Path(destination)
        if not source.is_file():
            raise PackageInspectionError("The selected source package does not exist.")
        if target.exists() and any(target.iterdir()):
            raise PackageInspectionError("Choose an empty folder for the porting workspace.")

        inspection = PackageInspector().inspect(source)
        analysis = PackageAnalyzer().analyze(str(source))
        compatibility = CompatibilityAdvisor().analyze(str(source))

        try:
            target.mkdir(parents=True, exist_ok=True)
            assets_dir = target / "assets"
            assets_dir.mkdir(exist_ok=True)
            copied: list[str] = []
            total = 0

            with ZipFile(source, "r") as archive:
                for info in archive.infolist():
                    if info.is_dir() or len(copied) >= self.MAX_FILES:
                        continue
                    archive_name = info.filename.replace("\\", "/")
                    relative = PurePosixPath(archive_name)
                    if relative.is_absolute() or not relative.parts or any(
                        part in {"", ".", ".."} for part in relative.parts
                    ):
                        continue
                    if PurePosixPath(archive_name).suffix.lower() not in self.ASSET_SUFFIXES:
                        continue
                    if info.file_size < 0 or info.file_size > self.MAX_FILE_BYTES:
                        continue
                    if total + info.file_size > self.MAX_TOTAL_BYTES:
                        continue
                    unix_mode = (info.external_attr >> 16) & 0xFFFF
                    if unix_mode and (unix_mode & 0o170000) == 0o120000:
                        continue

                    output = assets_dir.joinpath(*relative.parts)
                    output.parent.mkdir(parents=True, exist_ok=True)
                    data = archive.read(info)
                    if len(data) != info.file_size:
                        continue
                    output.write_bytes(data)
                    copied.append(str(Path("assets", *relative.parts)).replace("\\", "/"))
                    total += len(data)

            config = {
                "workspace_version": "1.0",
                "source_package": source.name,
                "package_type": inspection.package_type,
                "application_name": inspection.app_name,
                "publisher": inspection.publisher,
                "version": inspection.version,
                "product_id": inspection.product_id,
                "platform": analysis.platform,
                "framework": analysis.framework,
                "copied_assets": copied,
                "note": "This is a porting starter workspace, not a converted Android project or APK.",
            }
            (target / "porting_config.json").write_text(
                json.dumps(config, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )

            recommendation_lines = []
            for item in compatibility.findings:
                recommendation_lines.extend([
                    f"### {item.area}",
                    f"- Evidence: {item.evidence}",
                    f"- Suggested Android direction: {item.Android_direction}",
                    f"- Estimated effort: {item.effort}",
                    f"- Confidence: {item.confidence}",
                    "",
                ])

            plan = f"""# Android Porting Plan

## Source package

- File: `{source.name}`
- Type: {inspection.package_type}
- App name: {inspection.app_name or "Not identified"}
- Publisher: {inspection.publisher or "Not identified"}
- Version: {inspection.version or "Not identified"}
- Platform: {analysis.platform}
- Framework: {analysis.framework}

## Suggested implementation directions

{chr(10).join(recommendation_lines)}

## Analyzer warnings

{chr(10).join("- " + warning for warning in analysis.warnings)}

## Assets copied

{chr(10).join("- `" + item + "`" for item in copied) if copied else "No supported static assets were copied."}

## Work checklist

- [ ] Obtain and review the original source code, if available.
- [ ] List every screen and user-visible behavior.
- [ ] Identify Windows-only APIs and choose Android replacements.
- [ ] Rebuild the UI and application logic.
- [ ] Recreate permissions, storage, networking, media, and background behavior.
- [ ] Test on an Android device and document remaining differences.

## Important

{compatibility.general_note}

FoxWin does not extract or execute Windows binaries and does not generate an APK in this milestone.
"""
            (target / "PORTING_PLAN.md").write_text(plan, encoding="utf-8")
            readme = """# FoxWin Porting Workspace

This folder contains a generated analysis plan and selected static assets.

- `PORTING_PLAN.md`: recommended work areas and manual checklist.
- `porting_config.json`: machine-readable package summary.
- `assets/`: copied images, fonts, and media files that passed the export limits.

No Windows executable, DLL, or other application binary is converted or run.
Start implementation from original source code where possible.
"""
            (target / "README.md").write_text(readme, encoding="utf-8")
        except (OSError, ValueError, RuntimeError) as exc:
            raise PackageInspectionError(f"Could not create porting workspace: {exc}") from exc

        return target
