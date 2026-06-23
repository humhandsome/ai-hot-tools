import unittest
from pathlib import Path


WORKSPACE_ROOT = Path(__file__).resolve().parent.parent


class DefaultPathTests(unittest.TestCase):
    def test_default_local_scripts_target_v2_runtime(self):
        scripts = {
            "dev-web.ps1": "hotspot_v2.web:app",
            "dev-worker.ps1": "hotspot_v2.worker",
            "dev-scheduler.ps1": "hotspot_v2.scheduler",
            "dev-frontend.ps1": "npm-v2.ps1",
        }

        for script_name, expected_text in scripts.items():
            content = (WORKSPACE_ROOT / "scripts" / script_name).read_text(encoding="utf-8")
            self.assertIn(expected_text, content)

    def test_readme_marks_v2_as_default_and_legacy_as_frozen(self):
        readme = (WORKSPACE_ROOT / "README.md").read_text(encoding="utf-8")

        self.assertIn("The default local path is now the v2 Operational Intelligence Loop.", readme)
        self.assertIn("The legacy WSGI MVP runtime has been retired", readme)
        self.assertIn(".\\scripts\\dev-web.ps1", readme)
        self.assertNotIn(".\\scripts\\start-legacy-mvp.ps1", readme)


if __name__ == "__main__":
    unittest.main()
