# FoxWin Installer

A PySide6-based Windows Phone package inspection and porting assistant.

> **Important:** XAP and APPX packages are not Android APKs. This project inspects package metadata and helps prepare a port/rebuild; it does not claim to convert arbitrary Windows Phone binaries into working Android apps.

## Current milestone: 0.1.0 — Package Inspector

- Open `.xap`, `.appx`, and `.msix` packages.
- Inspect archive contents without extracting files.
- Read Windows Phone `WMAppManifest.xml` and Windows app `AppxManifest.xml`.
- Identify likely package family and display app metadata.
- Keep the core inspector independent of the UI for future Android/PC front ends.

## Requirements

- Python 3.10+
- PySide6

Install and run on a desktop:
```powershell
python -m pip install -r requirements.txt
python main.py
```

## Android status

The UI is written with PySide6/Qt, but producing an Android APK still requires a compatible Qt-for-Android deployment setup and Android SDK/NDK build tools. Those are not bundled in this repository. Android packaging is a later milestone; this first commit establishes the portable app-inspection core.

## Project layout

```
main.py
core/
  __init__.py
  package_inspector.py
requirements.txt
.gitignore
```

## Roadmap

1. Package inspection and manifest parsing.
2. Dependency and framework analysis.
3. Porting guidance for app logic and UI.
4. PC-assisted Android rebuild workflow.
5. Android deployment after a compatible toolchain is configured.

## License

MIT
