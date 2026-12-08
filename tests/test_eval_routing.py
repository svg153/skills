import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("validate_evals", ROOT / "scripts/validate-evals.py")
validator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validator)

class RoutingContractTests(unittest.TestCase):
    def errors(self, grader, positive=True, config=None):
        return validator.routing_errors([grader], positive, "demo", "skills/demo/SKILL.md",
                                        {"inject_skill_body": False} if config is None else config)

    def test_existing_lexical_contract_remains_valid(self):
        self.assertEqual(self.errors({"type": "trigger", "config": {
            "skill_path": "skills/demo/SKILL.md", "mode": "positive"}}), [])

    def test_actual_invocation_and_anti_invocation(self):
        self.assertEqual(self.errors({"type": "skill_invocation", "config": {
            "required_skills": ["demo"], "mode": "any_order"}}), [])
        self.assertEqual(self.errors({"type": "skill_invocation", "config": {
            "forbidden_skills": ["demo"]}}, False), [])

    def test_wrong_skill_and_wrong_polarity_rejected(self):
        self.assertTrue(self.errors({"type": "skill_invocation", "config": {
            "required_skills": ["other"], "mode": "any_order"}}))
        self.assertTrue(self.errors({"type": "skill_invocation", "config": {
            "required_skills": ["demo"], "mode": "any_order"}}, False))

    def test_injected_or_nudged_routing_is_not_natural(self):
        grader = {"type": "skill_invocation", "config": {
            "required_skills": ["demo"], "mode": "any_order"}}
        self.assertTrue(self.errors(grader, config={"inject_skill_body": True}))
        self.assertTrue(self.errors(grader, config={"inject_skill_body": False, "trigger_skill_routing": True}))

    def test_mixed_routing_contract_is_rejected(self):
        self.assertTrue(validator.routing_errors([{"type": "trigger"}, {"type": "skill_invocation"}],
                        True, "demo", "skills/demo/SKILL.md", {}))

if __name__ == "__main__":
    unittest.main()
