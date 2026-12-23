from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from briefgen.contracts import digest
from scripts import research_q8_targeted as targeted, research_q8_wording as w
from scripts.research_holistic import messages_for
from scripts.research_q8_inputs import check_packet
from test_q8_resolution import LOC, fixture


class WordingTests(TestCase):
    def test_copy_is_reversible_and_restricted_to_one_predicate_in_an_exact_message(self):
        packet = check_packet(fixture()[0])
        packet["complete_brief"]["example"] = {
            "scenario": "Compare two sustained tones.", "assumptions": "Use the setup.", "origin": ["s1"],
            "result": "Both have the same pitch. The sinusoidal tone sounds soft and round; the harmonic-rich "
                      "tone sounds brighter/buzzier.", "limits": "An illustration.", "steps": ["step-1"]}
        for key in ("assumptions", "scenario", "result", "limits"):
            packet["citation_map"][f"example/{key}[0]"] = packet["citation_map"][LOC]
        packet["citation_map"][w.TARGET] = packet["citation_map"][LOC]
        user = messages_for(packet)[1]
        old = deepcopy(user)
        expected = {**user, "content": user["content"].replace(w.OLD, w.NEW)}
        with patch.dict(w.MESSAGES, {digest(user): digest(expected)}, clear=True):
            self.assertEqual(w.clarify(user), expected)
            self.assertEqual(user, old)
            for other in (expected, {**user, "content": user["content"] + " "}, fixture()[0]):
                with self.assertRaises(ValueError):
                    w.clarify(other)
            with patch.object(w, "NEW", "audibly different"):
                with self.assertRaises(ValueError):
                    w.clarify(user)

    def test_only_the_two_descriptor_tokens_can_change(self):
        a = [1, 48826, 32459, 2]
        b = [1, 915, 25227, 2]
        w.check_tokens(a, b, True)
        w.check_tokens(a, list(a), False)
        for bad in (a, b[1:], b + [5], [0] + b[1:], [1, 915, 32459, 2], [1, 25227, 915, 2]):
            with self.assertRaises(ValueError):
                w.check_tokens(a, bad, True)
        with self.assertRaises(ValueError):
            w.check_tokens(a, b, False)

    def test_no_credit_for_unstable_controls_bad_repairs_or_wrong_targets(self):
        valid = {"execution": True, "record": True, "faithful": True, "science": True,
                 "actual": "accept", "locations": [], "passed": True}
        missed = {**valid, "science": False, "passed": False}
        fixed = {**valid, "actual": "material_correction", "locations": [w.TARGET]}
        before = {"accounting": True, "outcomes": {w.VALID: valid, w.FLAWED: missed}}
        after = {"accounting": True, "outcomes": {w.VALID: valid, w.FLAWED: fixed}}
        runs = dict(zip(w.TRIALS, (before, after, after, before), strict=True))
        for i, trial in enumerate(w.TRIALS):
            prior = dict(list(runs.items())[:i])
            self.assertEqual(w.next_trial(prior), trial)
            self.assertFalse(w.supported(prior))
        self.assertTrue(w.supported(runs))
        self.assertIsNone(w.next_trial(runs))
        for i, case, change in (
            (0, w.FLAWED, fixed), (0, w.FLAWED, {"actual": "withhold"}), (0, w.FLAWED, {"faithful": False}),
            (1, w.VALID, {"passed": False}), (1, w.FLAWED, {"passed": False}),
            (1, w.FLAWED, {"locations": [w.TARGET, "example/limits[1]"]}),
            (2, w.FLAWED, missed), (3, w.FLAWED, fixed), (3, w.VALID, {"passed": False})
        ):
            changed = {k: deepcopy(v) for k, v in runs.items()}
            list(changed.values())[i]["outcomes"][case].update(change)
            self.assertFalse(w.supported(changed))
            if i < 2:
                self.assertIsNone(w.next_trial(dict(list(changed.items())[:2])))
        with self.assertRaises(ValueError):
            w.next_trial({next(iter(runs)): {**before, "accounting": False}})

    def test_experiment_cannot_use_previous_budget_skip_or_retry(self):
        a, b, c, d = w.TRIALS
        self.assertEqual(list(w.roles(a)), [w.VALID, w.FLAWED])
        self.assertEqual(list(w.roles(c)), [w.FLAWED, w.VALID])
        for trial in (b, c, d):
            with self.assertRaises(ValueError):
                targeted.prepare(None, None, trial=trial)
        with TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "q8-1214-adjacent-frozen").mkdir()
            worker = folder / f"q8-1214-{a}-unit"
            worker.mkdir()
            targeted.first_attempt(folder, worker, a, [])
            retry = folder / f"q8-1214-{a}-retry"
            retry.mkdir()
            with self.assertRaises(ValueError):
                targeted.first_attempt(folder, retry, a, [])
            with self.assertRaises(ValueError):
                targeted.prepare(None, None, trial=a, previous=[worker.name] * 4)
