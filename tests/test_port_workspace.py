import json
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from core.port_workspace import PortWorkspaceBuilder
from core.package_inspector import PackageInspectionError


class PortWorkspaceBuilderTests(unittest.TestCase):
    def test_builds_plan_and_copies_safe_assets_only(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            package = root / "demo.xap"
            destination = root / "workspace"
            with ZipFile(package, "w") as archive:
                archive.writestr("WMAppManifest.xml", "<Deployment />")
                archive.writestr("Views/MainPage.xaml", "<Page />")
                archive.writestr("Assets/logo.png", b"image-data")
                archive.writestr("bin/App.dll", b"not copied")
                archive.writestr("../outside.png", b"unsafe")
            result = PortWorkspaceBuilder().build(package, destination)
            self.assertTrue((result / "PORTING_PLAN.md").is_file())
            self.assertTrue((result / "README.md").is_file())
            config = json.loads((result / "porting_config.json").read_text(encoding="utf-8"))
            self.assertEqual(config["copied_assets"], ["assets/Assets/logo.png"])
            self.assertEqual((result / "assets/Assets/logo.png").read_bytes(), b"image-data")
            self.assertFalse((root / "outside.png").exists())
            self.assertFalse((result / "bin/App.dll").exists())

    def test_refuses_nonempty_destination(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            package = root / "demo.xap"
            destination = root / "workspace"
            destination.mkdir()
            (destination / "keep.txt").write_text("keep")
            with ZipFile(package, "w") as archive:
                archive.writestr("WMAppManifest.xml", "<Deployment />")
            with self.assertRaises(PackageInspectionError):
                PortWorkspaceBuilder().build(package, destination)


if __name__ == "__main__":
    unittest.main()
