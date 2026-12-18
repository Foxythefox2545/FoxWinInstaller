import tempfile
import unittest
from pathlib import Path

from core.game_porting import GamePortingAnalyzer
from core.package_inspector import PackageInspectionError


class GamePortingAnalyzerTests(unittest.TestCase):
    def test_reports_assets_and_engine_clues(self):
        with tempfile.TemporaryDirectory() as folder:
            project = Path(folder) / "Android"
            assets = project / "app/src/main/assets/ported"
            assets.mkdir(parents=True)
            (assets / "globalgamemanagers").write_bytes(b"unity")
            (assets / "textures.png").write_bytes(b"image")
            report_path = GamePortingAnalyzer().write_report(project)
            report = report_path.read_text(encoding="utf-8")
            self.assertIn("Files inspected: 2", report)
            self.assertIn("Unity indicators", report)
            self.assertIn("not a game converter", report.lower())

    def test_requires_generated_project_assets_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(PackageInspectionError):
                GamePortingAnalyzer().analyze(folder)


if __name__ == "__main__":
    unittest.main()
