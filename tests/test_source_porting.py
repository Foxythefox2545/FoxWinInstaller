import tempfile
import unittest
from pathlib import Path

from core.package_inspector import PackageInspectionError
from core.source_porting import SourcePortingAssistant


class SourcePortingAssistantTests(unittest.TestCase):
    def test_scans_source_and_detects_xna_clues(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "Game.csproj").write_text("<Project><Reference Include='Microsoft.Xna.Framework' /></Project>", encoding="utf-8")
            (root / "Game.cs").write_text("public class Game { }", encoding="utf-8")
            (root / "bin").mkdir()
            (root / "bin" / "ignored.cs").write_text("ignored", encoding="utf-8")
            report_path = SourcePortingAssistant().write_report(root)
            report = report_path.read_text(encoding="utf-8")
            self.assertIn("XNA / MonoGame", report)
            self.assertIn("Game.cs", report)
            self.assertIn("does not", report)

    def test_rejects_missing_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(PackageInspectionError):
                SourcePortingAssistant().analyze(Path(folder) / "missing")


if __name__ == "__main__":
    unittest.main()
