# FoxWin Installer

A PySide6-based Windows Phone package inspection and Android porting assistant.

> **Important:** XAP and APPX packages are not Android APKs. FoxWin inspects package metadata and content to help plan a port or rebuild. It does not claim to convert arbitrary Windows Phone binaries into working Android apps.

## Current milestone: 0.4.0 — PC Porting Workspace

- Open `.xap`, `.appx`, and `.msix` packages.
- Read Windows Phone `WMAppManifest.xml` and Windows app `AppxManifest.xml`.
- Identify likely package family, framework, binaries, UI files, resources, and dependency indicators.
- Generate heuristic Android porting recommendations for UI, storage, networking, media, sensors, background work, games, and Windows Runtime APIs.
- Create a PC porting workspace containing a Markdown plan, JSON package summary, and selected static assets.
- Export only approved image, font, and media formats, with per-file and total size limits.
- Refuse non-empty destination folders and skip unsafe archive paths.
- Never extract or execute Windows binaries.

## Requirements

- Python 3.10+
- PySide6

Install and run:
```powershell
python -m pip install -r requirements.txt
python main.py
```

## Creating a porting workspace

1. Open a supported XAP, APPX, or MSIX package.
2. Select **Create porting workspace**.
3. Choose an empty destination folder.
4. Read `PORTING_PLAN.md` and review `porting_config.json`.
5. Use the copied static assets as references while rebuilding the app from original source code.

The generated workspace is a planning starter, not a converted Android Studio/Qt project or APK.

## Android status

The UI uses PySide6/Qt. Producing an Android APK still requires a compatible Qt-for-Android deployment setup and Android SDK/NDK build tools. These are not bundled here. FoxWin does not decompile Windows binaries, translate source code, or build an APK in this milestone.

## Project layout

```
main.py
core/
  __init__.py
  package_inspector.py
  analyzer.py
  compatibility.py
  port_workspace.py
tests/
  test_package_inspector.py
  test_analyzer.py
  test_compatibility.py
  test_port_workspace.py
.github/
  workflows/
    tests.yml
```

## Roadmap

1. Package inspection and manifest parsing. **(Complete)**
2. Dependency and framework analysis. **(Complete)**
3. Porting guidance and compatibility report. **(Complete)**
4. PC-assisted porting workspace. **(Current)**
5. Android project generation and deployment after a compatible toolchain is configured.

## License

MIT
