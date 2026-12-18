from __future__ import annotations

import json
import shutil
import xml.sax.saxutils as xml_escape
from pathlib import Path, PurePosixPath

from .package_inspector import PackageInspectionError


class AndroidProjectGenerator:
    """Generate a Java Android starter project from a FoxWin porting workspace."""

    def generate(self, workspace: str | Path, destination: str | Path) -> Path:
        source = Path(workspace)
        target = Path(destination)
        config_path = source / "porting_config.json"
        if not config_path.is_file():
            raise PackageInspectionError("The selected folder is not a FoxWin porting workspace.")
        if target.exists():
            if not target.is_dir():
                raise PackageInspectionError("The destination exists and is not a folder.")
            if any(target.iterdir()):
                raise PackageInspectionError("Choose an empty folder for the Android project.")

        try:
            config = json.loads(config_path.read_text(encoding="utf-8"))
            if not isinstance(config, dict):
                raise ValueError("Workspace configuration must be a JSON object.")

            app_name = str(config.get("application_name") or "Ported App").strip() or "Ported App"
            source_name = str(config.get("source_package") or "Unknown package")
            package_type = str(config.get("package_type") or "Unknown")
            copied_assets = config.get("copied_assets", [])
            if not isinstance(copied_assets, list):
                raise ValueError("copied_assets must be a list.")

            target.mkdir(parents=True, exist_ok=True)
            app_main = target / "app" / "src" / "main"
            java_dir = app_main / "java" / "com" / "foxwin" / "generatedport"
            values_dir = app_main / "res" / "values"
            assets_dir = app_main / "assets" / "ported"
            java_dir.mkdir(parents=True, exist_ok=True)
            values_dir.mkdir(parents=True, exist_ok=True)
            assets_dir.mkdir(parents=True, exist_ok=True)

            copied: list[str] = []
            workspace_assets = (source / "assets").resolve()
            for item in copied_assets:
                if not isinstance(item, str):
                    continue
                relative = PurePosixPath(item.replace("\\", "/"))
                if relative.is_absolute() or not relative.parts or relative.parts[0] != "assets":
                    continue
                if any(part in {"", ".", ".."} for part in relative.parts):
                    continue
                relative_asset = Path(*relative.parts[1:])
                candidate = (source / "assets" / relative_asset).resolve()
                if not candidate.is_relative_to(workspace_assets) or not candidate.is_file():
                    continue
                output = assets_dir / relative_asset
                output.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(candidate, output)
                copied.append(relative_asset.as_posix())

            safe_name = xml_escape.escape(app_name, {'"': "&quot;", "'": "&apos;"})
            safe_source = xml_escape.escape(source_name, {'"': "&quot;", "'": "&apos;"})
            safe_type = xml_escape.escape(package_type, {'"': "&quot;", "'": "&apos;"})
            (target / "settings.gradle").write_text(
                "pluginManagement {\n"
                "    repositories { google(); mavenCentral(); gradlePluginPortal() }\n"
                "}\n"
                "dependencyResolutionManagement {\n"
                "    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)\n"
                "    repositories { google(); mavenCentral() }\n"
                "}\n"
                "rootProject.name = 'FoxWinPort'\n"
                "include ':app'\n",
                encoding="utf-8",
            )
            (target / "build.gradle").write_text(
                "plugins {\n"
                "    id 'com.android.application' version '8.7.3' apply false\n"
                "}\n",
                encoding="utf-8",
            )
            (target / "gradle.properties").write_text(
                "org.gradle.jvmargs=-Xmx2048m -Dfile.encoding=UTF-8\n"
                "android.useAndroidX=true\n",
                encoding="utf-8",
            )
            (target / "app" / "build.gradle").write_text(
                "plugins { id 'com.android.application' }\n\n"
                "android {\n"
                "    namespace 'com.foxwin.generatedport'\n"
                "    compileSdk 35\n\n"
                "    defaultConfig {\n"
                "        applicationId 'com.foxwin.generatedport'\n"
                "        minSdk 23\n"
                "        targetSdk 35\n"
                "        versionCode 1\n"
                "        versionName '1.0'\n"
                "    }\n"
                "    compileOptions {\n"
                "        sourceCompatibility JavaVersion.VERSION_17\n"
                "        targetCompatibility JavaVersion.VERSION_17\n"
                "    }\n"
                "}\n",
                encoding="utf-8",
            )
            (app_main / "AndroidManifest.xml").write_text(
                '<?xml version="1.0" encoding="utf-8"?>\n'
                '<manifest xmlns:android="http://schemas.android.com/apk/res/android">\n'
                '    <application android:allowBackup="true" android:label="@string/app_name" '
                'android:supportsRtl="true" android:theme="@style/AppTheme">\n'
                '        <activity android:name=".MainActivity" android:exported="true">\n'
                '            <intent-filter>\n'
                '                <action android:name="android.intent.action.MAIN" />\n'
                '                <category android:name="android.intent.category.LAUNCHER" />\n'
                '            </intent-filter>\n'
                '        </activity>\n'
                '    </application>\n'
                '</manifest>\n',
                encoding="utf-8",
            )
            (values_dir / "strings.xml").write_text(
                '<?xml version="1.0" encoding="utf-8"?>\n'
                '<resources>\n'
                f'    <string name="app_name">{safe_name}</string>\n'
                f'    <string name="source_package">{safe_source}</string>\n'
                f'    <string name="source_type">{safe_type}</string>\n'
                '</resources>\n',
                encoding="utf-8",
            )
            (values_dir / "styles.xml").write_text(
                '<?xml version="1.0" encoding="utf-8"?>\n'
                '<resources>\n'
                '    <style name="AppTheme" parent="@android:style/Theme.Material.Light.NoActionBar">\n'
                '        <item name="android:fontFamily">sans</item>\n'
                '        <item name="android:colorAccent">#00BDEB</item>\n'
                '        <item name="android:statusBarColor">#091321</item>\n'
                '        <item name="android:navigationBarColor">#091321</item>\n'
                '    </style>\n'
                '</resources>\n',
                encoding="utf-8",
            )
            (java_dir / "MainActivity.java").write_text(
                """package com.foxwin.generatedport;

import android.app.Activity;
import android.os.Bundle;
import android.graphics.Color;
import android.view.Gravity;
import android.widget.LinearLayout;
import android.widget.TextView;

public class MainActivity extends Activity {
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setGravity(Gravity.CENTER);
        page.setPadding(28, 28, 28, 28);
        page.setBackgroundColor(Color.rgb(9, 19, 33));

        TextView title = new TextView(this);
        title.setText(getString(com.foxwin.generatedport.R.string.app_name));
        title.setTextColor(Color.rgb(32, 201, 243));
        title.setTextSize(28);
        title.setGravity(Gravity.CENTER);

        TextView details = new TextView(this);
        details.setText(
            "FoxWin Android port starter\\n\\n" +
            "Source: " + getString(com.foxwin.generatedport.R.string.source_package) + "\\n" +
            "Package type: " + getString(com.foxwin.generatedport.R.string.source_type) +
            "\\n\\nThis is a fresh Android shell. Rebuild the original app's screens and behavior here."
        );
        details.setTextColor(Color.rgb(220, 234, 245));
        details.setTextSize(16);
        details.setGravity(Gravity.CENTER);
        details.setPadding(0, 24, 0, 0);

        page.addView(title);
        page.addView(details);
        setContentView(page);
    }
}
""",
                encoding="utf-8",
            )
            (target / "BUILDING.md").write_text(
                "# Building the Android starter\n\n"
                "This is a Java Android project scaffold, not a converted Windows Phone app. "
                "Its starter screen is intentionally simple. Reimplement the original app's "
                "features using Android APIs and original source code where available.\n\n"
                "## Requirements\n\n"
                "- JDK 17 or newer (JDK 21 is suitable).\n"
                "- Gradle 8.9 or compatible Gradle tooling.\n"
                "- Android SDK Platform 35 and Android build-tools.\n"
                "- Internet access for the Android Gradle Plugin dependency on first build.\n\n"
                "The project uses Android Gradle Plugin 8.7.3 and compile/target SDK 35. "
                "No Gradle wrapper is included, and FoxWin does not install SDK components "
                "or build an APK. From this folder, run gradle assembleDebug after configuring "
                "the Android SDK. The APK, if successfully built, is normally under "
                "app/build/outputs/apk/debug/.\n\n"
                "## Imported assets\n\n"
                "Selected static assets copied from the FoxWin workspace are under "
                "app/src/main/assets/ported/. They are not automatically wired into the UI.\n\n"
                "## Source information\n\n"
                f"- Source package: {source_name}\n"
                f"- Package type: {package_type}\n"
                f"- App label: {app_name}\n"
                f"- Assets copied: {len(copied)}\n\n"
                "Windows EXE/DLL files and Windows-only APIs are not converted. "
                "Do not expect the original app to run until its functionality is rebuilt.\n",
                encoding="utf-8",
            )
            (target / "README.md").write_text(
                "# FoxWin Android Port Starter\n\n"
                "Generated by FoxWin Installer. Begin rebuilding the app in app/src/main. "
                "Read BUILDING.md before attempting a build.\n",
                encoding="utf-8",
            )
        except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
            raise PackageInspectionError(f"Could not generate Android project: {exc}") from exc

        return target
