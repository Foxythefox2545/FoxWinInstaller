from __future__ import annotations

import sys
import webbrowser
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QFileDialog, QFrame, QHBoxLayout, QLabel,
    QInputDialog, QMainWindow, QMessageBox, QPushButton, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from core.package_inspector import PackageInspector, PackageInspectionError
from core.analyzer import PackageAnalyzer
from core.compatibility import CompatibilityAdvisor
from core.port_workspace import PortWorkspaceBuilder
from core.android_project import AndroidProjectGenerator
from core.game_porting import GamePortingAnalyzer
from core.source_porting import SourcePortingAssistant
from core.android_build_assistant import AndroidBuildAssistant
from core.github_auth import (
    GitHubDeviceFlowWorker, GitHubRepositoryWorker,
    GitHubCreateRepositoryWorker, GitHubUploadAndroidProjectWorker, GitHubSession,
)


class FoxWinWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("FoxWin Installer — Porting Assistant")
        self.resize(1160, 780)
        self.inspector = PackageInspector()
        self.analyzer = PackageAnalyzer()
        self.advisor = CompatibilityAdvisor()
        self.workspace_builder = PortWorkspaceBuilder()
        self.android_generator = AndroidProjectGenerator()
        self.game_analyzer = GamePortingAnalyzer()
        self.source_assistant = SourcePortingAssistant()
        self.build_assistant = AndroidBuildAssistant()
        self.github_token: GitHubSession | None = None
        self.github_username: str | None = None
        self.github_worker: GitHubDeviceFlowWorker | None = None
        self.github_repository_worker: GitHubRepositoryWorker | None = None
        self.github_create_worker: GitHubCreateRepositoryWorker | None = None
        self.github_upload_worker: GitHubUploadAndroidProjectWorker | None = None
        self.github_selected_repository: dict | None = None
        self.current_path: str | None = None
        self._build_ui()

    def _build_ui(self) -> None:
        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(12)

        heading = QLabel("FoxWin Installer")
        heading.setStyleSheet("font-size: 28px; font-weight: 700; color: #20c9f3;")
        subtitle = QLabel("Windows Phone package inspection and Android porting guidance")
        subtitle.setStyleSheet("color: #a9bfd0; font-size: 13px;")
        layout.addWidget(heading)
        layout.addWidget(subtitle)

        panel = QFrame()
        panel.setStyleSheet("QFrame { background: #142338; border: 1px solid #28435d; border-radius: 12px; }")
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(16, 16, 16, 16)

        actions = QHBoxLayout()
        self.open_button = QPushButton("Open package")
        self.open_button.clicked.connect(self.open_package)
        self.analyze_button = QPushButton("Analyze contents")
        self.analyze_button.setEnabled(False)
        self.analyze_button.clicked.connect(self.analyze_package)
        self.port_button = QPushButton("Generate porting report")
        self.port_button.setEnabled(False)
        self.port_button.clicked.connect(self.generate_porting_report)
        self.workspace_button = QPushButton("Create porting workspace")
        self.workspace_button.setEnabled(False)
        self.workspace_button.clicked.connect(self.create_porting_workspace)
        self.android_button = QPushButton("Generate Android project")
        self.android_button.setEnabled(False)
        self.android_button.clicked.connect(self.generate_android_project)
        self.game_report_button = QPushButton("Analyze game project")
        self.game_report_button.clicked.connect(self.analyze_game_project)
        self.source_report_button = QPushButton("Analyze source code")
        self.source_report_button.clicked.connect(self.analyze_source_code)
        for button in (self.open_button, self.analyze_button, self.port_button, self.workspace_button, self.android_button, self.game_report_button, self.source_report_button):
            button.setStyleSheet(
                "QPushButton { background: #19bde8; color: #061521; border: 0; "
                "border-radius: 8px; padding: 10px 14px; font-weight: 700; }"
                "QPushButton:hover { background: #55d8f7; }"
                "QPushButton:disabled { background: #405568; color: #a7b6c4; }"
            )
        self.file_label = QLabel("No package selected")
        self.file_label.setStyleSheet("color: #dceaf5;")
        actions.addWidget(self.open_button)
        actions.addWidget(self.analyze_button)
        actions.addWidget(self.port_button)
        actions.addWidget(self.workspace_button)
        actions.addWidget(self.android_button)
        actions.addWidget(self.game_report_button)
        actions.addWidget(self.source_report_button)
        actions.addWidget(self.file_label, 1)
        panel_layout.addLayout(actions)

        build_actions = QHBoxLayout()
        self.build_check_button = QPushButton('Check Android build readiness')
        self.build_check_button.clicked.connect(self.check_android_build_readiness)
        self.build_check_button.setStyleSheet('QPushButton { background: #20d6b0; color: #061521; border: 0; border-radius: 8px; padding: 10px 14px; font-weight: 700; } QPushButton:hover { background: #65ebcd; }')
        build_actions.addWidget(self.build_check_button)
        self.github_build_button = QPushButton("Build APK on GitHub")
        self.github_build_button.clicked.connect(self.open_github_android_build)
        self.github_build_button.setStyleSheet('QPushButton { background: #19bde8; color: #061521; border: 0; border-radius: 8px; padding: 10px 14px; font-weight: 700; } QPushButton:hover { background: #55d8f7; }')
        build_actions.addWidget(self.github_build_button)
        self.github_login_button = QPushButton("Connect GitHub")
        self.github_login_button.clicked.connect(self.connect_github)
        self.github_login_button.setStyleSheet('QPushButton { background: #20d6b0; color: #061521; border: 0; border-radius: 8px; padding: 10px 14px; font-weight: 700; } QPushButton:hover { background: #65ebcd; }')
        build_actions.addWidget(self.github_login_button)
        self.github_create_repository_button = QPushButton("Create repository")
        self.github_create_repository_button.setEnabled(False)
        self.github_create_repository_button.clicked.connect(self.create_github_repository)
        self.github_create_repository_button.setStyleSheet('QPushButton { background: #203750; color: #eaf5ff; border: 1px solid #3c617f; border-radius: 8px; padding: 10px 14px; font-weight: 700; } QPushButton:hover { background: #2d4d69; } QPushButton:disabled { color: #8293a3; background: #263545; }')
        build_actions.addWidget(self.github_create_repository_button)
        self.github_repositories_button = QPushButton("Choose repository")
        self.github_repositories_button.setEnabled(False)
        self.github_repositories_button.clicked.connect(self.load_github_repositories)
        self.github_repositories_button.setStyleSheet('QPushButton { background: #203750; color: #eaf5ff; border: 1px solid #3c617f; border-radius: 8px; padding: 10px 14px; font-weight: 700; } QPushButton:hover { background: #2d4d69; } QPushButton:disabled { color: #8293a3; background: #263545; }')
        build_actions.addWidget(self.github_repositories_button)
        self.github_upload_button = QPushButton("Upload Android project")
        self.github_upload_button.setEnabled(False)
        self.github_upload_button.clicked.connect(self.upload_android_project_to_github)
        self.github_upload_button.setStyleSheet('QPushButton { background: #20d6b0; color: #061521; border: 0; border-radius: 8px; padding: 10px 14px; font-weight: 700; } QPushButton:hover { background: #65ebcd; } QPushButton:disabled { background: #405568; color: #a7b6c4; }')
        build_actions.addWidget(self.github_upload_button)
        self.github_status_label = QLabel("GitHub: not connected")
        self.github_status_label.setStyleSheet("color: #a9bfd0; padding-left: 6px;")
        build_actions.addWidget(self.github_status_label)
        build_actions.addStretch(1)
        panel_layout.addLayout(build_actions)

        self.summary = QLabel("Open a .xap, .appx, or .msix package to begin.")
        self.summary.setWordWrap(True)
        self.summary.setStyleSheet("color: #dceaf5; padding: 8px 0;")
        panel_layout.addWidget(self.summary)

        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Section / Property", "Details"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setAlternatingRowColors(True)
        self.table.setWordWrap(True)
        self.table.setStyleSheet(
            "QTableWidget { background: #0c1726; color: #eaf5ff; gridline-color: #263d55; "
            "border: 0; } QHeaderView::section { background: #203750; color: #eaf5ff; padding: 8px; border: 0; }"
        )
        panel_layout.addWidget(self.table, 1)
        layout.addWidget(panel, 1)

        foot = QLabel("Porting guidance is advisory. Windows binaries are not directly executable on Android.")
        foot.setStyleSheet("color: #7892a8; font-size: 11px;")
        layout.addWidget(foot)
        self.setCentralWidget(root)
        self.setStyleSheet("QMainWindow { background: #091321; }")

    def _show_rows(self, rows: list[tuple[str, str]]) -> None:
        self.table.setRowCount(len(rows))
        for row, (key, value) in enumerate(rows):
            self.table.setItem(row, 0, QTableWidgetItem(key))
            self.table.setItem(row, 1, QTableWidgetItem(value))
        self.table.resizeRowsToContents()
        self.table.resizeColumnsToContents()

    def open_package(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Open Windows Phone package", str(Path.home()),
            "Windows Phone packages (*.xap *.appx *.msix);;All files (*)",
        )
        if not path:
            return
        try:
            result = self.inspector.inspect(path)
        except (PackageInspectionError, OSError) as exc:
            QMessageBox.warning(self, "Could not inspect package", str(exc))
            return

        self.current_path = path
        self.analyze_button.setEnabled(True)
        self.port_button.setEnabled(True)
        self.workspace_button.setEnabled(True)
        self.android_button.setEnabled(True)
        self.file_label.setText(Path(path).name)
        self.summary.setText(
            f"{result.package_type} • {result.file_count} archive entries • {result.size_bytes:,} bytes"
        )
        self._show_rows([
            ("Package", result.package_name),
            ("Detected type", result.package_type),
            ("Application name", result.app_name or "Not found in manifest"),
            ("Publisher", result.publisher or "Not found in manifest"),
            ("Version", result.version or "Not found in manifest"),
            ("Product ID", result.product_id or "Not found in manifest"),
            ("Manifest", result.manifest_name or "Not found"),
            ("Porting note", result.porting_note),
        ])

    def analyze_package(self) -> None:
        if not self.current_path:
            return
        try:
            report = self.analyzer.analyze(self.current_path)
        except (PackageInspectionError, OSError) as exc:
            QMessageBox.warning(self, "Analysis failed", str(exc))
            return

        def listing(items: tuple[str, ...]) -> str:
            return "\n".join(items) if items else "None detected"

        rows = [
            ("Platform family", report.platform),
            ("Likely framework", report.framework),
            ("Compiled binaries", listing(report.binary_files)),
            ("UI files", listing(report.ui_files)),
            ("Resources", listing(report.resource_files)),
            ("Dependency indicators", listing(report.dependency_files)),
            ("Manifest / notable files", listing(report.notable_files)),
            ("Uncompressed package size", f"{report.total_uncompressed_bytes:,} bytes"),
        ]
        rows.extend((f"Porting warning {i + 1}", warning) for i, warning in enumerate(report.warnings))
        self.summary.setText("Package analysis complete.")
        self._show_rows(rows)

    def generate_porting_report(self) -> None:
        if not self.current_path:
            return
        try:
            report = self.advisor.analyze(self.current_path)
        except (PackageInspectionError, OSError) as exc:
            QMessageBox.warning(self, "Porting report failed", str(exc))
            return

        rows = []
        for index, finding in enumerate(report.findings, start=1):
            rows.extend([
                (f"Recommendation {index} — {finding.area}", finding.Android_direction),
                (f"Evidence {index}", finding.evidence),
                (f"Estimated effort {index}", finding.effort),
                (f"Confidence {index}", finding.confidence),
            ])
        rows.append(("Important limitation", report.general_note))
        self.summary.setText(
            f"Porting report generated: {len(report.findings)} compatibility area(s) identified."
        )
        self._show_rows(rows)


    def generate_android_project(self) -> None:
        workspace = QFileDialog.getExistingDirectory(
            self, "Select an existing FoxWin porting workspace", str(Path.home())
        )
        if not workspace:
            return
        destination = QFileDialog.getExistingDirectory(
            self, "Choose an empty folder for the Android project", str(Path.home())
        )
        if not destination:
            return
        try:
            created = self.android_generator.generate(workspace, destination)
        except (PackageInspectionError, OSError) as exc:
            QMessageBox.warning(self, "Android project generation failed", str(exc))
            return

        self.summary.setText(f"Android starter project created: {created}")
        self._show_rows([
            ("Project folder", str(created)),
            ("Java entry point", str(created / "app/src/main/java/com/foxwin/generatedport/MainActivity.java")),
            ("Android manifest", str(created / "app/src/main/AndroidManifest.xml")),
            ("Build instructions", str(created / "BUILDING.md")),
            ("Assets", "Selected static assets copied into app/src/main/assets/ported"),
            ("APK status", "Not built. Android SDK and Gradle must be configured separately."),
        ])
        QMessageBox.information(
            self, "Android project ready",
            "The Java Android starter project was generated. Read BUILDING.md for build requirements."
        )


    def analyze_game_project(self) -> None:
        project = QFileDialog.getExistingDirectory(
            self, "Select the generated Android project folder", str(Path.home())
        )
        if not project:
            return
        try:
            report_path = self.game_analyzer.write_report(project)
            report = self.game_analyzer.analyze(project)
        except (PackageInspectionError, OSError) as exc:
            QMessageBox.warning(self, "Game analysis failed", str(exc))
            return

        rows = [
            ("Android project", str(report.project)),
            ("Imported asset files", str(report.file_count)),
            ("Imported asset size", f"{report.total_bytes:,} bytes"),
            ("Possible engine clues", "\n".join(report.engine_clues)),
            ("File types", "\n".join(f"{ext}: {count}" for ext, count in report.extension_counts) or "None"),
            ("Notable files", "\n".join(report.notable_files) or "None"),
            ("Report saved", str(report_path)),
        ]
        rows.extend((f"Porting note {index + 1}", warning) for index, warning in enumerate(report.warnings))
        self.summary.setText(f"Game asset analysis complete: {report.file_count} file(s) inspected.")
        self._show_rows(rows)
        QMessageBox.information(
            self, "Game analysis complete",
            "Saved GAME_PORTING_REPORT.md in the Android project folder."
        )


    def analyze_source_code(self) -> None:
        source_folder = QFileDialog.getExistingDirectory(
            self, "Select a folder containing authorized source code", str(Path.home())
        )
        if not source_folder:
            return
        try:
            report = self.source_assistant.analyze(source_folder)
            report_path = self.source_assistant.write_report(source_folder)
        except (PackageInspectionError, OSError) as exc:
            QMessageBox.warning(self, "Source analysis failed", str(exc))
            return

        rows = [
            ("Source folder", str(report.source_root)),
            ("Supported files inspected", str(report.files_scanned)),
            ("Files skipped", str(report.skipped_count)),
            ("Technology clues", "\\n".join(report.technology_clues)),
            ("Project files", "\\n".join(report.project_files) or "None detected"),
            ("Source inventory", "\\n".join(f"{ext}: {count}" for ext, count in report.extension_counts) or "None"),
            ("Report saved", str(report_path)),
        ]
        rows.extend((f"Note {index + 1}", warning) for index, warning in enumerate(report.warnings))
        self.summary.setText(f"Source analysis complete: {report.files_scanned} supported file(s) inspected.")
        self._show_rows(rows)
        QMessageBox.information(
            self, "Source analysis complete",
            "Saved SOURCE_PORTING_PLAN.md in the selected source folder."
        )

    def check_android_build_readiness(self) -> None:
        import os
        project = QFileDialog.getExistingDirectory(self, 'Select the generated Android project folder', str(Path.home()))
        if not project:
            return
        sdk = None
        sdk_env = os.environ.get('ANDROID_SDK_ROOT') or os.environ.get('ANDROID_HOME')
        if not sdk_env or not Path(sdk_env).is_dir():
            sdk = QFileDialog.getExistingDirectory(self, 'Optional: select your Android SDK folder (Cancel if you do not have one)', 'D:/Android/Sdk')
            if not sdk:
                sdk = None
        try:
            report = self.build_assistant.analyze(project, sdk_path=sdk)
            report_path = self.build_assistant.write_report(report)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, 'Build readiness check failed', str(exc))
            return
        rows = [('Android project', str(report.project)), ('Overall status', 'READY TO ATTEMPT A BUILD' if report.ready else 'NOT READY — requirements are missing')]
        rows.extend((item.name + ' [' + item.status + ']', item.details) for item in report.checks)
        rows.append(('Report saved', str(report_path)))
        self.summary.setText('Build prerequisites appear present. No APK was built.' if report.ready else str(len(report.blockers)) + ' build requirement(s) missing. No APK was built.')
        self._show_rows(rows)
        QMessageBox.information(self, 'Build readiness check complete', 'Saved BUILD_READINESS_REPORT.md.\n\n' + ('Basic prerequisites appear present.' if report.ready else str(len(report.blockers)) + ' requirement(s) are missing.') + ' FoxWin did not run Gradle, install tools, or create an APK.')

    def open_github_android_build(self) -> None:
        workflow_url = "https://github.com/Foxythefox2545/FoxWinInstaller/actions/workflows/android-apk.yml"
        answer = QMessageBox.question(
            self,
            "Build APK on GitHub",
            "FoxWin will open the GitHub Actions workflow page.\n\n"
            "Before starting the build, make sure sonic4-1_android is committed "
            "and pushed to the FoxWinInstaller repository.\n\n"
            "On GitHub, choose 'Run workflow' to start the cloud build. "
            "The APK will appear under Artifacts when the run succeeds.\n\n"
            "Open the workflow page now?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.Yes,
        )
        if answer == QMessageBox.Yes:
            webbrowser.open(workflow_url)

    def connect_github(self) -> None:
        if self.github_token:
            answer = QMessageBox.question(
                self,
                "Disconnect GitHub",
                "Disconnect the current GitHub account from this FoxWin session?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if answer == QMessageBox.Yes:
                self.github_token = None
                self.github_username = None
                self.github_selected_repository = None
                self.github_repositories_button.setEnabled(False)
                self.github_create_repository_button.setEnabled(False)
                self.github_upload_button.setEnabled(False)
                self.github_status_label.setText("GitHub: not connected")
                self.github_login_button.setText("Connect GitHub")
            return

        if self.github_worker is not None and self.github_worker.isRunning():
            QMessageBox.information(self, "GitHub sign-in", "A GitHub sign-in is already in progress.")
            return

        self.github_login_button.setEnabled(False)
        self.github_login_button.setText("Connecting...")
        self.github_worker = GitHubDeviceFlowWorker()
        self.github_worker.device_code_ready.connect(self._github_device_code_ready)
        self.github_worker.authenticated.connect(self._github_authenticated)
        self.github_worker.failed.connect(self._github_auth_failed)
        self.github_worker.finished.connect(self._github_worker_finished)
        self.github_worker.start()

    def _github_device_code_ready(self, user_code: str, verification_uri: str, expires_in: int) -> None:
        QDesktopServices.openUrl(QUrl(verification_uri))
        QMessageBox.information(
            self,
            "Authorize FoxWin Installer",
            "GitHub's authorization page has been opened.\n\n"
            f"Enter this one-time code on GitHub:\n\n{user_code}\n\n"
            f"The code expires in about {max(1, expires_in // 60)} minute(s). "
            "Keep this code private and only enter it on github.com.",
        )

    def _github_authenticated(self, username: str, token_data: dict) -> None:
        self.github_token = GitHubSession(token_data)
        self.github_username = username
        self.github_status_label.setText(f"GitHub: connected as {username}")
        self.github_login_button.setText("Disconnect GitHub")
        self.github_repositories_button.setEnabled(True)
        self.github_create_repository_button.setEnabled(True)
        self.github_upload_button.setEnabled(self.github_selected_repository is not None)
        QMessageBox.information(
            self,
            "GitHub connected",
            f"FoxWin is connected to GitHub as {username}.\n\n"
            "Access and refresh tokens are kept in memory for this session and are not written to a file. FoxWin refreshes expiring sessions automatically.",
        )

    def create_github_repository(self) -> None:
        if not self.github_token:
            QMessageBox.information(self, "GitHub", "Connect your GitHub account first.")
            return
        if self.github_create_worker is not None and self.github_create_worker.isRunning():
            QMessageBox.information(self, "Create repository", "A repository is already being created.")
            return

        name, accepted = QInputDialog.getText(
            self, "Create GitHub repository", "Repository name:"
        )
        if not accepted:
            return
        name = name.strip()
        if not name:
            QMessageBox.warning(self, "Create repository", "Enter a repository name.")
            return

        description, accepted = QInputDialog.getText(
            self, "Repository description", "Description (optional):"
        )
        if not accepted:
            return

        answer = QMessageBox.question(
            self,
            "Confirm repository creation",
            f"Create the PRIVATE GitHub repository '{name}' under {self.github_username}?\n\n"
            "FoxWin will create it with an initial README. It will remain private unless you change its visibility on GitHub.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return

        self.github_create_repository_button.setEnabled(False)
        self.github_create_repository_button.setText("Creating...")
        self.github_create_worker = GitHubCreateRepositoryWorker(
            self.github_token, name, description.strip()
        )
        self.github_create_worker.repository_created.connect(self._github_repository_created)
        self.github_create_worker.failed.connect(self._github_repository_create_failed)
        self.github_create_worker.finished.connect(self._github_repository_create_finished)
        self.github_create_worker.start()

    def _github_repository_created(self, repository: dict) -> None:
        self.github_selected_repository = repository
        full_name = repository["full_name"]
        self.github_status_label.setText(
            f"GitHub: {self.github_username} • {full_name}"
        )
        self.github_upload_button.setEnabled(self.github_token is not None)
        self.summary.setText(f"Created and selected private repository: {full_name}")
        self._show_rows([
            ("GitHub account", self.github_username or ""),
            ("Created repository", full_name),
            ("Visibility", "Private"),
            ("Default branch", repository.get("default_branch", "main")),
            ("Description", repository.get("description") or "No description"),
            ("Next step", "Upload the Android project from FoxWin, then request its cloud APK build."),
        ])
        QMessageBox.information(
            self, "Repository created",
            f"Created and selected {full_name}.\n\n"
            "No project files have been uploaded yet."
        )

    def _github_repository_create_failed(self, message: str) -> None:
        QMessageBox.warning(self, "Could not create repository", message)

    def _github_repository_create_finished(self) -> None:
        self.github_create_repository_button.setEnabled(self.github_token is not None)
        self.github_create_repository_button.setText("Create repository")

    def load_github_repositories(self) -> None:
        if not self.github_token:
            QMessageBox.information(self, "GitHub", "Connect your GitHub account first.")
            return
        if self.github_repository_worker is not None and self.github_repository_worker.isRunning():
            QMessageBox.information(self, "GitHub repositories", "The repository list is already loading.")
            return

        self.github_repositories_button.setEnabled(False)
        self.github_repositories_button.setText("Loading...")
        self.github_repository_worker = GitHubRepositoryWorker(self.github_token)
        self.github_repository_worker.repositories_loaded.connect(self._github_repositories_loaded)
        self.github_repository_worker.failed.connect(self._github_repositories_failed)
        self.github_repository_worker.finished.connect(self._github_repositories_finished)
        self.github_repository_worker.start()

    def _github_repositories_loaded(self, repositories: list) -> None:
        if not repositories:
            QMessageBox.information(
                self,
                "GitHub repositories",
                "No repositories were returned for this account. Make sure FoxWin has permission to access your repositories.",
            )
            return

        labels = []
        by_label = {}
        for repository in repositories:
            full_name = repository["full_name"]
            description = repository.get("description") or "No description"
            label = f"{full_name} — {description[:75]}"
            labels.append(label)
            by_label[label] = repository

        current_label = None
        if self.github_selected_repository:
            selected_name = self.github_selected_repository.get("full_name")
            current_label = next((label for label in labels if label.startswith(selected_name + " —")), None)
        chosen, accepted = QInputDialog.getItem(
            self,
            "Choose GitHub repository",
            "Select a repository for the next FoxWin publishing step:",
            labels,
            labels.index(current_label) if current_label in labels else 0,
            False,
        )
        if accepted and chosen in by_label:
            self.github_selected_repository = by_label[chosen]
            self.github_status_label.setText(
                f"GitHub: {self.github_username} • {self.github_selected_repository['full_name']}"
            )
            self.github_upload_button.setEnabled(self.github_token is not None)
            self.summary.setText(
                "GitHub repository selected. FoxWin has not uploaded or changed any files."
            )
            self._show_rows([
                ("GitHub account", self.github_username or ""),
                ("Selected repository", self.github_selected_repository["full_name"]),
                ("Default branch", self.github_selected_repository.get("default_branch", "main")),
                ("Description", self.github_selected_repository.get("description") or "No description"),
                ("Visibility", "Private" if self.github_selected_repository.get("private") else "Public"),
            ("Next step", "Upload the Android project with the new Upload Android project button."),
            ])

    def _github_repositories_failed(self, message: str) -> None:
        QMessageBox.warning(self, "Could not load repositories", message)

    def _github_repositories_finished(self) -> None:
        self.github_repositories_button.setEnabled(self.github_token is not None)
        self.github_repositories_button.setText("Choose repository")



    def upload_android_project_to_github(self) -> None:
        if not self.github_token:
            QMessageBox.information(self, "GitHub", "Connect your GitHub account first.")
            return
        if not self.github_selected_repository:
            QMessageBox.information(self, "GitHub", "Choose a repository first.")
            return
        if self.github_upload_worker is not None and self.github_upload_worker.isRunning():
            QMessageBox.information(self, "Upload Android project", "An upload is already running.")
            return

        start_folder = "D:/FoxWinInstaller/sonic4-1_android"
        if not Path(start_folder).is_dir():
            start_folder = str(Path.home())
        project_folder = QFileDialog.getExistingDirectory(
            self, "Select the generated Android project folder", start_folder
        )
        if not project_folder:
            return

        repository = self.github_selected_repository
        full_name = repository["full_name"]
        branch = repository.get("default_branch") or "main"
        visibility = "private" if repository.get("private") else "public"
        answer = QMessageBox.question(
            self,
            "Confirm Android project upload",
            f"Upload this Android project to {full_name} ({visibility})?\\n\\n"
            "FoxWin will create or replace sonic4-1_android.zip in the repository. "
            "The archive excludes build caches, local.properties, and signing-key files. "
            "A successful upload automatically starts the GitHub Actions APK build.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return

        self.github_upload_button.setEnabled(False)
        self.github_upload_button.setText("Uploading...")
        self.github_upload_worker = GitHubUploadAndroidProjectWorker(
            self.github_token, full_name, branch, project_folder
        )
        self.github_upload_worker.uploaded.connect(self._github_android_project_uploaded)
        self.github_upload_worker.failed.connect(self._github_android_project_upload_failed)
        self.github_upload_worker.finished.connect(self._github_android_project_upload_finished)
        self.github_upload_worker.start()

    def _github_android_project_uploaded(self, result: dict) -> None:
        self.summary.setText(
            f"Android project uploaded to {result['repository']}. GitHub Actions should start the APK build."
        )
        rows = [
            ("Repository", result["repository"]),
            ("Branch", result["branch"]),
            ("Project files", str(result["file_count"])),
            ("Uncompressed size", f"{result['source_bytes']:,} bytes"),
            ("Uploaded archive", f"{result['archive_bytes']:,} bytes"),
            ("APK build", "Triggered by the upload; check GitHub Actions for the result."),
        ]
        if result.get("url"):
            rows.append(("Uploaded archive", result["url"]))
        self._show_rows(rows)
        QMessageBox.information(
            self,
            "Android project uploaded",
            f"Uploaded {result['file_count']} project file(s) to {result['repository']}.\\n\\n"
            "The upload should automatically trigger the GitHub Actions APK build. "
            "The APK will be available as a workflow artifact if the build succeeds.",
        )

    def _github_android_project_upload_failed(self, message: str) -> None:
        QMessageBox.warning(self, "Android project upload failed", message)

    def _github_android_project_upload_finished(self) -> None:
        self.github_upload_button.setEnabled(
            self.github_token is not None and self.github_selected_repository is not None
        )
        self.github_upload_button.setText("Upload Android project")

    def _github_auth_failed(self, message: str) -> None:
        self.github_status_label.setText("GitHub: not connected")
        QMessageBox.warning(self, "GitHub sign-in failed", message)

    def _github_worker_finished(self) -> None:
        self.github_login_button.setEnabled(True)
        if self.github_token is None:
            self.github_login_button.setText("Connect GitHub")

    def create_porting_workspace(self) -> None:
        if not self.current_path:
            return
        destination = QFileDialog.getExistingDirectory(
            self, "Choose an empty folder for the porting workspace", str(Path.home())
        )
        if not destination:
            return
        try:
            created = self.workspace_builder.build(self.current_path, destination)
        except (PackageInspectionError, OSError) as exc:
            QMessageBox.warning(self, "Workspace creation failed", str(exc))
            return

        self.summary.setText(f"Porting workspace created: {created}")
        self._show_rows([
            ("Workspace folder", str(created)),
            ("Porting plan", str(created / "PORTING_PLAN.md")),
            ("Configuration", str(created / "porting_config.json")),
            ("Assets", "Selected static images, fonts, and media only"),
            ("Not included", "Windows DLLs, EXEs, and executable code"),
            ("Next step", "Open PORTING_PLAN.md and begin rebuilding from original source code."),
        ])
        QMessageBox.information(
            self, "Workspace ready",
            "The porting workspace was created. It contains a plan, JSON configuration, and selected static assets."
        )


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("FoxWin Installer")
    window = FoxWinWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
