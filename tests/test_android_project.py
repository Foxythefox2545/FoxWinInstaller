import json
import tempfile
import unittest
from pathlib import Path

from core.android_project import AndroidProjectGenerator
from core.package_inspector import PackageInspectionError


class AndroidProjectGeneratorTests(unittest.TestCase):
    def test_generates_java_android_project_and_copies_assets(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            workspace = root / "workspace"
            (workspace / "assets" / "images").mkdir(parents=True)
            (workspace / "assets" / "images" / "logo.png").write_bytes(b"png")
            (workspace / "porting_config.json").write_text(json.dumps({
                "application_name": "Demo App",
                "source_package": "demo.xap",
                "package_type": "XAP",
                "copied_assets": ["assets/images/logo.png"],
            }), encoding="utf-8")
            output = root / "android-project"

            result = AndroidProjectGenerator().generate(workspace, output)

            self.assertTrue((result / "settings.gradle").is_file())
            self.assertTrue((result / "app" / "build.gradle").is_file())
            self.assertTrue((result / "app" / "src" / "main" / "AndroidManifest.xml").is_file())
            self.assertTrue((result / "app" / "src" / "main" / "java" / "com" / "foxwin" /
                             "generatedport" / "MainActivity.java").is_file())
            self.assertEqual(
                (result / "app" / "src" / "main" / "assets" / "ported" / "images" / "logo.png").read_bytes(),
                b"png",
            )
            self.assertIn("not a converted", (result / "BUILDING.md").read_text(encoding="utf-8"))

    def test_refuses_nonempty_destination(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            workspace = root / "workspace"
            workspace.mkdir()
            (workspace / "porting_config.json").write_text("{}", encoding="utf-8")
            output = root / "android-project"
            output.mkdir()
            (output / "keep.txt").write_text("keep", encoding="utf-8")
            with self.assertRaises(PackageInspectionError):
                AndroidProjectGenerator().generate(workspace, output)

    def test_requires_workspace_config(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with self.assertRaises(PackageInspectionError):
                AndroidProjectGenerator().generate(root / "missing", root / "output")


if __name__ == "__main__":
    unittest.main()
