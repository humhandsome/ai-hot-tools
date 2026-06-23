import subprocess
import sys
import unittest


class RuntimeBoundaryTests(unittest.TestCase):
    def test_v2_entrypoints_do_not_load_the_legacy_package(self):
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                (
                    "import sys; "
                    "import hotspot_v2.web, hotspot_v2.worker, hotspot_v2.scheduler; "
                    "raise SystemExit(1 if 'hotspot_app' in sys.modules else 0)"
                ),
            ],
            capture_output=True,
            text=True,
        )

        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
