import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from core.analyzer import PackageAnalyzer


class PackageAnalyzerTests(unittest.TestCase):
    def test_detects_xap_silverlight_content(self):
        with tempfile.TemporaryDirectory() as folder:
            package = Path(folder) / "sample.xap"
            with ZipFile(package, "w") as archive:
                archive.writestr("WMAppManifest.xml", "<Deployment />")
                archive.writestr("App.xaml", "<Application />")
                archive.writestr("Sample.dll", b"assembly")
                archive.writestr("Assets/logo.png", b"image")
            report = PackageAnalyzer().analyze(str(package))
            self.assertIn("XAP-style", report.platform)
            self.assertIn("Silverlight", report.framework)
            self.assertEqual(report.binary_files, ("Sample.dll",))
            self.assertEqual(report.ui_files, ("App.xaml",))
            self.assertEqual(report.resource_files, ("Assets/logo.png",))

    def test_detects_appx_framework_indicators(self):
        with tempfile.TemporaryDirectory() as folder:
            package = Path(folder) / "sample.appx"
            with ZipFile(package, "w") as archive:
                archive.writestr("AppxManifest.xml", "<Package />")
                archive.writestr("Microsoft.UI.Xaml.dll", b"assembly")
                archive.writestr("MainPage.xaml", "<Page />")
            report = PackageAnalyzer().analyze(str(package))
            self.assertIn("APPX/MSIX", report.platform)
            self.assertIn("WinUI", report.framework)


if __name__ == "__main__":
    unittest.main()
