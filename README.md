# FoxWin Installer

A PySide6-based Windows Phone package inspection and Android porting assistant.

> **Important:** XAP and APPX packages are not Android APKs. FoxWin inspects package metadata and content to help plan a port or rebuild. It does not claim to convert arbitrary Windows Phone binaries into working Android apps.

## Current milestone: 0.14.0 — Chunked Android Project Upload

- Open .xap, .appx, and .msix packages.
- Inspect manifests, framework clues, binaries, UI files, resources, and dependencies.
- Generate heuristic Android porting recommendations.
- Create a PC porting workspace with a Markdown plan, JSON summary, and selected static assets.
- Generate a Java Android project scaffold from an existing FoxWin workspace.
- Inventory imported game assets, summarize file types, and report cautious engine/technology clues.
- Save a `GAME_PORTING_REPORT.md` in the generated Android project folder.
- Scan authorized source folders for supported code and project files, with common build/cache folders excluded.
- Detect cautious technology clues such as Silverlight, XNA/MonoGame, Unity, Unreal, Godot, and Android.
- Generate a `SOURCE_PORTING_PLAN.md` with an inventory and practical Android rebuild checklist.
- Check generated Android projects for required Gradle files, Java 17+, Gradle availability, Android SDK Platform 35, and Android build-tools.
- Connect a GitHub account from inside FoxWin using GitHub's Device Flow; no browser callback server or client secret is used.
- Request access to repositories and GitHub Actions workflow files (`repo` and `workflow` scopes). The `repo` scope is broader and allows FoxWin to access private repositories.
- Keep access and refresh tokens in memory for the current app session only; FoxWin does not save them to a plaintext file. Automatically refresh expiring GitHub OAuth sessions and retain rotated refresh tokens. Android projects are uploaded in small chunks and the APK workflow is dispatched only after the complete upload.
- Load the signed-in user's repositories, including private repositories, inside FoxWin and select a target repository.
- Create a new private GitHub repository by default from inside FoxWin, with a confirmation prompt and an initial README.
- Upload a generated Android project from FoxWin to the selected repository as a single ZIP commit. Build caches, `local.properties`, and signing-key files are excluded.
- Automatically trigger the GitHub Actions Android APK workflow when the project archive is uploaded.
- Build the debug APK in GitHub Actions using hosted Java, Gradle, and Android SDK tools; the resulting APK is published as a workflow artifact when the build succeeds.
- Save a `BUILD_READINESS_REPORT.md` with missing prerequisites and next steps, without running a build or installing software.
- Include Gradle project files, an Android manifest, a Java MainActivity, app resources, build notes, and selected assets.
- Refuse non-empty destination folders and validate copied asset paths.
- Never extract or execute Windows binaries.

## Requirements

- Python 3.10+
- PySide6

Install and run:
```powershell
python -m pip install -r requirements.txt
python main.py
```

## Workflow

1. Open a supported XAP, APPX, or MSIX package.
2. Select **Create porting workspace** and choose an empty folder.
3. Select **Generate Android project**.
4. Choose the porting workspace created in step 2.
5. Choose a different empty folder for the Android project.
6. Read the generated BUILDING.md and start rebuilding the original app's functionality in Java.\n7. Optionally select **Analyze source code** and choose a folder containing source code to create `SOURCE_PORTING_PLAN.md`.
8. Select **Check Android build readiness**, choose the generated Android project folder, and optionally choose your Android SDK folder if it is not configured in environment variables.
9. Select **Connect GitHub** and approve FoxWin in GitHub to link your account for this session.
10. Select **Choose repository** to load repositories (including private ones), or **Create repository** to create a new private repository inside FoxWin.
11. Select **Upload Android project**, choose the generated Android project folder (for example `D:\\FoxWinInstaller\\sonic4-1_android`), and confirm the upload. FoxWin uploads `sonic4-1_android.zip`; this automatically starts the cloud APK build.
12. Open the repository's **Actions** tab to monitor the build. When successful, open the run and download the `FoxWin-Android-Debug-APK` artifact.

## Android build requirements

The generated starter targets Android SDK 35 and uses Android Gradle Plugin 8.7.3. Building it requires JDK 17 or newer, Gradle 8.9-compatible tooling, Android SDK Platform 35, and Android build-tools. JDK 21 is suitable. The project does not include a Gradle wrapper, install SDK components, or build an APK.

The user's existing PC setup may not have the Android SDK components or Gradle required to build. FoxWin only generates project files; it does not install them.

## Important limitations

The generated project is a fresh Android shell, not a converted application. Static assets are copied for reference, but Windows EXE/DLL binaries and Windows-only APIs are not converted. Recreate app screens and behavior using Android APIs and original source code where available. A real port requires source-level implementation and testing.

## Project layout

```
main.py
core/
  package_inspector.py
  analyzer.py
  compatibility.py
  port_workspace.py
  android_project.py
  android_build_assistant.py
  game_porting.py
tests/
  test_package_inspector.py
  test_analyzer.py
  test_compatibility.py
  test_port_workspace.py
  test_android_project.py
.github/workflows/tests.yml
```

## Roadmap

1. Package inspection and manifest parsing. **(Complete)**
2. Dependency and framework analysis. **(Complete)**
3. Porting guidance and compatibility report. **(Complete)**
4. PC-assisted porting workspace. **(Complete)**
5. Android Java project scaffold generation. **(Complete)**
6. Game asset inventory and heuristic engine clues. **(Current)**
7. Source-level porting helpers. **(Complete)**
8. Android build prerequisite checker. **(Complete)**
9. GitHub Device Flow sign-in. **(Complete)**
10. Private GitHub repository support and in-app repository creation. **(Complete)**
11. In-app Android project upload and GitHub Actions APK build. **(Current)**

## License

MIT
