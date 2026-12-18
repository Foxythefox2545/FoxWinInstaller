from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from .package_inspector import PackageInspectionError


@dataclass(frozen=True)
class GamePortingReport:
    project: Path
    asset_root: Path
    file_count: int
    total_bytes: int
    extension_counts: tuple[tuple[str, int], ...]
    engine_clues: tuple[str, ...]
    notable_files: tuple[str, ...]
    warnings: tuple[str, ...]

    def to_markdown(self) -> str:
        lines = [
            "# FoxWin Game Porting Report",
            "",
            f"- Android project: `{self.project}`",
            f"- Imported asset folder: `{self.asset_root}`",
            f"- Files inspected: {self.file_count}",
            f"- Total imported size: {self.total_bytes:,} bytes",
            "",
            "## Possible engine / technology clues",
            "",
        ]
        lines.extend(f"- {item}" for item in self.engine_clues)
        lines.extend(["", "## File types", ""])
        if self.extension_counts:
            lines.extend(f"- `{ext}`: {count}" for ext, count in self.extension_counts)
        else:
            lines.append("- No imported files found.")
        lines.extend(["", "## Notable files", ""])
        lines.extend(f"- `{item}`" for item in self.notable_files)
        if not self.notable_files:
            lines.append("- No engine-marker filenames detected.")
        lines.extend(["", "## Porting notes", ""])
        lines.extend(f"- {item}" for item in self.warnings)
        lines.extend([
            "",
            "## What this report does not do",
            "",
            "This is a static inventory, not a game converter. It does not execute, decompile, "
            "or translate Windows binaries, recover missing source code, or recreate gameplay. "
            "Engine clues are heuristic and must be confirmed from legitimate source/project files.",
            "",
        ])
        return "\n".join(lines)


class GamePortingAnalyzer:
    """Inventory imported game assets and report cautious engine hints."""

    ENGINE_MARKERS = {
        "Unity": ("unityplayer", "globalgamemanagers", "il2cpp", "resources.assets"),
        "Unreal Engine": ("ue4game", "ue5game", "unrealengine", ".pak", ".uasset", ".umap"),
        "XNA / MonoGame": (".xnb", ".spritefont", "microsoft.xna"),
        "Web-based": ("index.html", "cordova.js", "wwwroot"),
        "Godot": (".pck", "project.godot", "godot"),
    }

    def analyze(self, project: str | Path) -> GamePortingReport:
        root = Path(project)
        if not root.is_dir():
            raise PackageInspectionError("Select an existing generated Android project folder.")
        asset_root = root / "app" / "src" / "main" / "assets" / "ported"
        if not asset_root.is_dir():
            raise PackageInspectionError(
                "Imported assets folder was not found. Select the generated Android project, "
                "not the original workspace."
            )

        files: list[Path] = []
        for path in asset_root.rglob("*"):
            if path.is_symlink() or not path.is_file():
                continue
            try:
                if path.resolve().is_relative_to(asset_root.resolve()):
                    files.append(path)
            except OSError:
                continue

        counts = Counter(path.suffix.lower() or "[no extension]" for path in files)
        names = [path.relative_to(asset_root).as_posix() for path in files]
        lower_names = [name.lower() for name in names]
        clues: list[str] = []
        for engine, markers in self.ENGINE_MARKERS.items():
            hits = [marker for marker in markers if any(marker in name for name in lower_names)]
            if hits:
                clues.append(f"{engine} indicators: {', '.join(hits[:6])}. This is a hint, not confirmation.")
        if not clues:
            clues.append("No recognizable engine markers found in the imported asset filenames.")

        notable = tuple(
            name for name in names
            if Path(name).suffix.lower() in {
                ".xnb", ".pak", ".uasset", ".umap", ".pck", ".json", ".xml",
                ".xaml", ".dll", ".exe", ".so", ".html", ".js"
            } or any(token in name.lower() for token in (
                "globalgamemanagers", "unityplayer", "il2cpp", "ue4game", "ue5game"
            ))
        )[:80]

        total_bytes = sum(path.stat().st_size for path in files)
        warnings = [
            "Imported assets are resources only; they do not contain the complete game logic by themselves.",
            "Windows executables, DLLs, XNA assemblies, and Windows Phone APIs cannot be run directly by Android.",
            "A genuine port generally needs the original source/project and a compatible engine or a deliberate rewrite.",
        ]
        if not files:
            warnings.insert(0, "The imported assets folder is empty; regenerate the workspace with suitable static assets selected.")
        return GamePortingReport(
            project=root,
            asset_root=asset_root,
            file_count=len(files),
            total_bytes=total_bytes,
            extension_counts=tuple(sorted(counts.items(), key=lambda item: (-item[1], item[0]))),
            engine_clues=tuple(clues),
            notable_files=notable,
            warnings=tuple(warnings),
        )

    def write_report(self, project: str | Path) -> Path:
        report = self.analyze(project)
        destination = report.project / "GAME_PORTING_REPORT.md"
        try:
            destination.write_text(report.to_markdown(), encoding="utf-8")
        except OSError as exc:
            raise PackageInspectionError(f"Could not write game porting report: {exc}") from exc
        return destination
