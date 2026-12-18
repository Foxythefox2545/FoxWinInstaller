# FoxWin Installer

A PySide6-based Windows Phone package inspection and Android porting assistant.

> **Important:** XAP and APPX packages are not Android APKs. FoxWin inspects package metadata and content to help plan a port or rebuild. It does not claim to convert arbitrary Windows Phone binaries into working Android apps.

## Current milestone: 0.3.0 — Android Porting Assistant

- Open `.xap`, `.appx`, and `.msix` packages.
- Read Windows Phone `WMAppManifest.xml` and Windows app `AppxManifest.xml`.
- Identify likely package family, framework, binaries, UI files, resources, and dependency indicators.
- Generate heuristic Android porting recommendations for UI, storage, networking, media, sensors, background work, games, and Windows Runtime APIs.
- Show evidence markers, estimated effort, and confidence for each recommendation.
- Inspect archives without extracting or executing their contents.

## Requirements

- Python 3.10+
- PySide6

Install and run:
```powershell
python -m pip install -r requirements.txt
python main.py
```

## Android status

The UI uses PySide6/Qt. Producing an Android APK still requires a compatible Qt-for-Android deployment setup and Android SDK/NDK build tools. These are not bundled here. The current application is a desktop analysis tool; it does not decompile Windows binaries, translate source code, or build an APK.

## Project layout

```
main.py
core/
  __init__.py
  package_inspector.py
  analyzer.py
  compatibility.py
tests/
  test_package_inspector.py
  test_analyzer.py
  test_compatibility.py
.github/
  workflows/
    tests.yml
```

## Roadmap

1. Package inspection and manifest parsing. **(Complete)**
2. Dependency and framework analysis. **(Complete)**
3. Porting guidance and compatibility report. **(Current)**
4. PC-assisted Android rebuild workflow.
5. Android deployment after a compatible toolchain is configured.

## License

MIT
