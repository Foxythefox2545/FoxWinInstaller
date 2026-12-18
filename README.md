# FoxWin Installer

A PySide6-based Windows Phone package inspection and porting assistant.

> **Important:** XAP and APPX packages are not Android APKs. FoxWin inspects package metadata and content to help plan a port or rebuild. It does not claim to convert arbitrary Windows Phone binaries into working Android apps.

## Current milestone: 0.2.0 — Package Analyzer

- Open `.xap`, `.appx`, and `.msix` packages.
- Read Windows Phone `WMAppManifest.xml` and Windows app `AppxManifest.xml`.
- Identify likely package family and framework indicators.
- List compiled binaries, UI files, resources, dependency indicators, and notable manifest files.
- Generate advisory warnings for Android port planning.
- Inspect archives without extracting or modifying their contents.

## Requirements

- Python 3.10+
- PySide6

Install and run:
```powershell
python -m pip install -r requirements.txt
python main.py
```

## Android status

The UI uses PySide6/Qt. Producing an Android APK still requires a compatible Qt-for-Android deployment setup and Android SDK/NDK build tools. These are not bundled here. The analyzer is a desktop milestone and does not itself execute or convert Windows binaries.

## Project layout

```
main.py
core/
  __init__.py
  package_inspector.py
  analyzer.py
tests/
  test_package_inspector.py
  test_analyzer.py
.github/
  workflows/
    tests.yml
```

## Roadmap

1. Package inspection and manifest parsing.
2. Dependency and framework analysis. **(Current)**
3. Porting guidance and compatibility report.
4. PC-assisted Android rebuild workflow.
5. Android deployment after a compatible toolchain is configured.

## License

MIT
