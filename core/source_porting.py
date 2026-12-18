from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from .package_inspector import PackageInspectionError


@dataclass(frozen=True)
class SourcePortingReport:
    source_root: Path
    files_scanned: int
    source_files: tuple[str, ...]
    project_files: tuple[str, ...]
    extension_counts: tuple[tuple[str, int], ...]
    technology_clues: tuple[str, ...]
    skipped_count: int
    warnings: tuple[str, ...]

    def to_markdown(self) -> str:
        lines = [
            "# FoxWin Source Porting Plan",
            "",
            f"- Source folder: `{self.source_root}`",
            f"- Files inspected: {self.files_scanned}",
            f"- Files skipped: {self.skipped_count}",
            "",
            "## Technology clues",
            "",
        ]
        lines.extend(f"- {item}" for item in self.technology_clues)
        lines.extend(["", "## Project and build files", ""])
        lines.extend(f"- `{item}`" for item in self.project_files)
        if not self.project_files:
            lines.append("- No recognized project/solution files found.")
        lines.extend(["", "## Source inventory", ""])
        lines.extend(f"- `{ext}`: {count}" for ext, count in self.extension_counts)
        if not self.source_files:
            lines.append("- No supported source files found.")
        lines.extend(["", "## Suggested Android rebuild workflow", ""])
        lines.extend([
            "1. Confirm the original project builds in its intended development environment.",
            "2. Identify the app entry point, screens, game loop, input handling, and save-data format.",
            "3. Separate platform-independent logic from Windows Phone-specific APIs.",
            "4. Reimplement UI, input, storage, audio, graphics, and lifecycle behavior with Android-compatible APIs.",
            "5. Replace unsupported libraries with compatible implementations; do not copy Windows binaries into the Android app.",
            "6. Port one small feature at a time and test it on an Android device or emulator.",
            "",
            "## Important limitations",
            "",
            "This report inventories filenames and lightweight project metadata only. It does not compile, "
            "execute, decompile, or automatically translate source code. Technology clues are heuristic. "
            "Only inspect and port source code you are authorized to use.",
            "",
        ])
        lines.extend(["## Notes", ""])
        lines.extend(f"- {item}" for item in self.warnings)
        return "\n".join(lines)


class SourcePortingAssistant:
    """Safely inventory a user-provided source tree for an Android rebuild."""

    SOURCE_SUFFIXES = {
        ".cs", ".xaml", ".cpp", ".c", ".h", ".hpp", ".java", ".kt",
        ".js", ".ts", ".html", ".htm", ".css", ".xml", ".json",
        ".py", ".gradle", ".properties", ".shader", ".glsl",
    }
    PROJECT_SUFFIXES = {".sln", ".csproj", ".vcxproj", ".fsproj", ".xcodeproj", ".godot"}
    SKIP_DIRS = {
        ".git", ".hg", ".svn", ".vs", ".idea", "__pycache__", "bin", "obj",
        "node_modules", "packages", "build", "dist", ".gradle",
    }
    MAX_FILES = 5000

    def analyze(self, source_folder: str | Path) -> SourcePortingReport:
        root = Path(source_folder)
        if not root.is_dir():
            raise PackageInspectionError("Select an existing folder containing source code.")
        source_files: list[str] = []
        project_files: list[str] = []
        counts: Counter[str] = Counter()
        clues: set[str] = set()
        skipped = 0
        inspected = 0

        markers = {
            "Windows Phone / Silverlight": ("microsoft.phone", "silverlight", "phoneapplicationpage"),
            "XNA / MonoGame": ("microsoft.xna", "monogame", "contentpipeline"),
            "Unity": ("unityengine", "unityproject", "assets/scripts"),
            "Unreal Engine": ("unrealengine", "uproject", "uobject"),
            "Godot": ("project.godot", "extends node", "extends characterbody"),
            "Android / Java": ("android.app.activity", "androidx.", "androidmanifest.xml"),
        }

        for current, dirs, filenames in __import__("os").walk(root, followlinks=False):
            dirs[:] = [
                name for name in dirs
                if name.lower() not in self.SKIP_DIRS
                and not (Path(current) / name).is_symlink()
            ]
            for filename in filenames:
                path = Path(current) / filename
                if path.is_symlink() or not path.is_file():
                    skipped += 1
                    continue
                suffix = path.suffix.lower()
                rel = path.relative_to(root).as_posix()
                if suffix not in self.SOURCE_SUFFIXES and suffix not in self.PROJECT_SUFFIXES:
                    skipped += 1
                    continue
                if inspected >= self.MAX_FILES:
                    skipped += 1
                    continue
                try:
                    if path.stat().st_size > 1_000_000:
                        skipped += 1
                        continue
                except OSError:
                    skipped += 1
                    continue

                inspected += 1
                counts[suffix or "[no extension]"] += 1
                if suffix in self.PROJECT_SUFFIXES:
                    project_files.append(rel)
                else:
                    source_files.append(rel)

                if suffix in {".csproj", ".sln", ".xml", ".json", ".config", ".gradle", ".properties", ".cs"}:
                    try:
                        sample = path.read_text(encoding="utf-8-sig", errors="ignore")[:100_000].lower()
                    except OSError:
                        continue
                    for technology, tokens in markers.items():
                        if any(token in sample or token in rel.lower() for token in tokens):
                            clues.add(technology)

        if not clues:
            clues.add("No specific engine or platform identified from the scanned source files.")
        warnings = [
            "The scanner reads only supported text-source and project files; it ignores binaries and common build/cache folders.",
            "A source file's presence does not prove that its dependencies or APIs are Android-compatible.",
        ]
        if not source_files:
            warnings.append("No supported source files were found. Check that you selected the source-code folder, not only an exported package.")
        if inspected >= self.MAX_FILES:
            warnings.append(f"Scan limit reached ({self.MAX_FILES} supported files); remaining files were not inspected.")
        return SourcePortingReport(
            source_root=root,
            files_scanned=inspected,
            source_files=tuple(sorted(source_files)[:500]),
            project_files=tuple(sorted(project_files)[:200]),
            extension_counts=tuple(sorted(counts.items(), key=lambda item: (-item[1], item[0]))),
            technology_clues=tuple(sorted(clues)),
            skipped_count=skipped,
            warnings=tuple(warnings),
        )

    def write_report(self, source_folder: str | Path, destination: str | Path | None = None) -> Path:
        report = self.analyze(source_folder)
        output = Path(destination) if destination else report.source_root / "SOURCE_PORTING_PLAN.md"
        try:
            output.write_text(report.to_markdown(), encoding="utf-8")
        except OSError as exc:
            raise PackageInspectionError(f"Could not write source porting plan: {exc}") from exc
        return output
