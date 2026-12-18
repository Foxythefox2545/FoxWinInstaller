import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from core.compatibility import CompatibilityAdvisor


class CompatibilityAdvisorTests(unittest.TestCase):
    def test_detects_ui_storage_and_networking_hints(self):
        with tempfile.TemporaryDirectory() as folder:
            package = Path(folder) / "sample.xap"
            with ZipFile(package, "w") as archive:
                archive.writestr("WMAppManifest.xml", "<Deployment />")
                archive.writestr("Views/MainPage.xaml", "<Page />")
                archive.writestr("Settings/IsolatedStorageSettings.cs", "class Settings {}")
                archive.writestr("App.config", "<add type='System.Net.Http.HttpClient' />")
            report = CompatibilityAdvisor().analyze(str(package))
            areas = {item.area for item in report.findings}
            self.assertIn("User interface", areas)
            self.assertIn("Local storage", areas)
            self.assertIn("Networking", areas)

    def test_returns_manual_review_finding_when_no_markers(self):
        with tempfile.TemporaryDirectory() as folder:
            package = Path(folder) / "unknown.appx"
            with ZipFile(package, "w") as archive:
                archive.writestr("AppxManifest.xml", "<Package />")
                archive.writestr("Assets/logo.png", b"image")
            report = CompatibilityAdvisor().analyze(str(package))
            self.assertEqual(len(report.findings), 1)
            self.assertIn("No recognizable", report.findings[0].area)


if __name__ == "__main__":
    unittest.main()
