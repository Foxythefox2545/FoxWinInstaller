import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from core.package_inspector import PackageInspector


class PackageInspectorTests(unittest.TestCase):
    def test_reads_windows_phone_manifest(self):
        with tempfile.TemporaryDirectory() as folder:
            package = Path(folder) / "sample.xap"
            manifest = """<?xml version="1.0"?>
            <Deployment xmlns="http://schemas.microsoft.com/client/2007/deployment"
                        xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml">
              <App Title="Sample Fox App" ProductID="{1234}" Version="1.2.3.4"
                   Publisher="Foxy" />
            </Deployment>"""
            with ZipFile(package, "w") as archive:
                archive.writestr("WMAppManifest.xml", manifest)
                archive.writestr("Assets/icon.png", b"test")
            result = PackageInspector().inspect(package)
            self.assertEqual(result.package_type, "Windows Phone XAP")
            self.assertEqual(result.app_name, "Sample Fox App")
            self.assertEqual(result.version, "1.2.3.4")

    def test_rejects_unknown_extension(self):
        with tempfile.TemporaryDirectory() as folder:
            package = Path(folder) / "sample.zip"
            package.write_bytes(b"")
            with self.assertRaises(Exception):
                PackageInspector().inspect(package)


if __name__ == "__main__":
    unittest.main()
