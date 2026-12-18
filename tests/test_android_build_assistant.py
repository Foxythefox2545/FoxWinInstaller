import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from core.android_build_assistant import AndroidBuildAssistant

class AndroidBuildAssistantTests(unittest.TestCase):
    def make_project(self, root):
        project = root / 'android'
        for relative in AndroidBuildAssistant.REQUIRED_FILES:
            path = project / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('test', encoding='utf-8')
        return project

    def test_reports_missing_tools_and_writes_report(self):
        with tempfile.TemporaryDirectory() as folder:
            project = self.make_project(Path(folder))
            with patch.dict(os.environ, {}, clear=True), patch('core.android_build_assistant.shutil.which', return_value=None):
                report = AndroidBuildAssistant().analyze(project, sdk_path=Path(folder) / 'missing')
            self.assertFalse(report.ready)
            self.assertTrue(any(x.name == 'Gradle' and x.status == 'MISSING' for x in report.checks))
            output = AndroidBuildAssistant().write_report(report)
            self.assertTrue(output.is_file())
            self.assertIn('No APK was built', output.read_text(encoding='utf-8'))

    def test_rejects_missing_project(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(ValueError):
                AndroidBuildAssistant().analyze(Path(folder) / 'absent')

if __name__ == '__main__':
    unittest.main()
