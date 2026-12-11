"""Immutable task verifier wrapper (exit 0=PASS, 10=INVALID_SUBMISSION, other=GRADER_ERROR)."""

import json
import os
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from verifier_engine import GraderInfraError, grade_task

EXPECTED_SLUG = 'ros2-rt-sensor-skew-control'
APP_DIR = pathlib.Path(os.environ.get("APP_DIR", "/app"))


class TestTaskVerification(unittest.TestCase):
    def test_declared_outputs_pass(self) -> None:
        ok, report = grade_task(EXPECTED_SLUG, APP_DIR)
        print("VERIFIER_REPORT=" + json.dumps(report, sort_keys=True, allow_nan=False))
        self.assertTrue(ok, f'Task {EXPECTED_SLUG} failed verification: {json.dumps(report, sort_keys=True, allow_nan=False)}')


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(TestTaskVerification)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if result.testsRun != 1 or result.skipped or result.errors:
        sys.exit(2)
    sys.exit(0 if result.wasSuccessful() else 10)
