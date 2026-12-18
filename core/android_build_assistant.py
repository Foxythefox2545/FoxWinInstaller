from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

@dataclass(frozen=True)
class Check:
    name: str
    status: str
    details: str

@dataclass(frozen=True)
class BuildReadinessReport:
    project: Path
    checks: tuple[Check, ...]

    @property
    def blockers(self) -> tuple[Check, ...]:
        return tuple(item for item in self.checks if item.status == 'MISSING')

    @property
    def ready(self) -> bool:
        return not self.blockers

class AndroidBuildAssistant:
    REQUIRED_FILES = (
        'settings.gradle', 'build.gradle', 'gradle.properties', 'app/build.gradle',
        'app/src/main/AndroidManifest.xml',
        'app/src/main/java/com/foxwin/generatedport/MainActivity.java',
    )

    def analyze(self, project, sdk_path=None, java_home=None, gradle_path=None):
        root = Path(project).expanduser().resolve()
        if not root.is_dir():
            raise ValueError('Select an existing Android project folder.')
        checks = []
        missing = [name for name in self.REQUIRED_FILES if not (root / name).is_file()]
        checks.append(Check('Android project files', 'MISSING' if missing else 'PASS',
                            'Missing: ' + ', '.join(missing) if missing else 'All expected starter files are present.'))
        gradle = str(gradle_path) if gradle_path else shutil.which('gradle')
        if gradle:
            checks.append(Check('Gradle', 'PASS', 'Found ' + gradle + '; version not executed or verified.'))
        elif (root / 'gradlew').is_file() or (root / 'gradlew.bat').is_file():
            checks.append(Check('Gradle', 'CHECK', 'Wrapper script found but was not executed.'))
        else:
            checks.append(Check('Gradle', 'MISSING', 'No Gradle command or wrapper found. Gradle 8.9-compatible tooling is required.'))
        home = Path(java_home).expanduser() if java_home else (Path(os.environ['JAVA_HOME']) if os.environ.get('JAVA_HOME') else None)
        java = str(home / 'bin' / ('java.exe' if os.name == 'nt' else 'java')) if home and (home / 'bin' / ('java.exe' if os.name == 'nt' else 'java')).is_file() else shutil.which('java')
        if not java:
            checks.append(Check('Java', 'MISSING', 'Java not found. JDK 17 or newer is required.'))
        else:
            try:
                result = subprocess.run([java, '-version'], capture_output=True, text=True, timeout=5, check=False)
                line = ((result.stderr or result.stdout).strip().splitlines() or ['Version unavailable'])[0]
                import re
                match = re.search(r'version \\"?(?:1\\.)?(\\d+)', line)
                version = int(match.group(1)) if match else 0
                status = 'PASS' if result.returncode == 0 and version >= 17 else ('MISSING' if version and version < 17 else 'CHECK')
                checks.append(Check('Java', status, line + (' (JDK 17+ requirement met).' if status == 'PASS' else '')))
            except (OSError, subprocess.TimeoutExpired) as exc:
                checks.append(Check('Java', 'CHECK', 'Could not verify Java: ' + str(exc)))
        sdk_value = sdk_path or os.environ.get('ANDROID_SDK_ROOT') or os.environ.get('ANDROID_HOME')
        sdk = Path(sdk_value).expanduser() if sdk_value else None
        if not sdk or not sdk.is_dir():
            checks.append(Check('Android SDK', 'MISSING', 'SDK folder not found. Set ANDROID_SDK_ROOT/ANDROID_HOME or select the SDK folder.'))
        else:
            platform = sdk / 'platforms' / 'android-35' / 'android.jar'
            tools_dir = sdk / 'build-tools'
            tool_found = tools_dir.is_dir() and any(p.is_dir() and any((p / n).is_file() for n in ('aapt.exe','aapt','aapt2.exe','aapt2')) for p in tools_dir.iterdir())
            absent = []
            if not platform.is_file(): absent.append('platforms/android-35/android.jar')
            if not tool_found: absent.append('build-tools (aapt/aapt2)')
            checks.append(Check('Android SDK', 'MISSING' if absent else 'PASS', 'Missing: ' + ', '.join(absent) if absent else 'SDK Platform 35 and build-tools detected in ' + str(sdk)))
        checks.append(Check('First build dependencies', 'CHECK', 'Internet may be needed on the first build to download Android Gradle Plugin 8.7.3 and dependencies.'))
        checks.append(Check('APK output', 'CHECK', 'No APK was built. This checker never runs Gradle or installs tools.'))
        return BuildReadinessReport(root, tuple(checks))

    def write_report(self, report):
        lines = ['# Android Build Readiness Report', '', '- Project: ' + str(report.project), '- Overall status: ' + ('READY TO ATTEMPT A BUILD' if report.ready else 'NOT READY'), '- No build was started and no APK was created.', '', '| Check | Status | Details |', '|---|---|---|']
        for item in report.checks:
            details = item.details.replace('|', '\\|').replace('\\n', ' ')
            lines.append('| ' + item.name + ' | ' + item.status + ' | ' + details + ' |')
        lines.extend(['', '## Next step', '', 'Resolve each MISSING item and run the check again.' if report.blockers else 'Review CHECK items, then follow BUILDING.md to build manually.', ''])
        output = report.project / 'BUILD_READINESS_REPORT.md'
        output.write_text('\\n'.join(lines), encoding='utf-8')
        return output
