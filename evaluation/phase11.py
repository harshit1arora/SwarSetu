"""Run with python -m evaluation.phase11. No provider credentials or real accounts."""
import json
import sys
import unittest
from tests.test_phase11 import Claims


def run():
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(Claims)
    result=unittest.TextTestRunner(stream=sys.stderr).run(suite)
    counts=Claims.metrics
    report={
        "scope":"local authenticated fixture via HTTP, text only",
        "languages":len(counts["languages"]),
        "valid_paired_answers":counts["controls"],
        "corrupted_replies_tested":counts["mutations"],
        "fabricated_claims_released":counts["leaks"],
        "allowed_fabricated_claims":0,
        "test_methods":result.testsRun,
        "failures":len(result.failures)+len(result.errors),
    }
    passed=(result.wasSuccessful() and not result.skipped and counts["controls"]==13
            and len(counts["languages"])==13 and counts["mutations"]>=32 and counts["leaks"]==0)
    report["release_gate"]="pass" if passed else "fail"
    print(json.dumps(report,indent=2))
    return 0 if passed else 1


if __name__=="__main__":
    raise SystemExit(run())
