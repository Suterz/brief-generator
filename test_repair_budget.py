from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr, redirect_stdout
import io
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from briefgen import __main__ as cli
from briefgen.contracts import digest, read, save
from briefgen.repair_budget import (
    ENVIRONMENT_KEY, bind_budget, claim, repair_settings, ticket_history, verify_budget,
)
from briefgen.semantic import run
from briefgen.workflow import prepare
from scripts import staged_web_job
from scripts.evaluate_brief_workflow import evaluation_limit
from scripts.research_benchmark import make_bundle


class RepairBudgetTests(unittest.TestCase):
    def test_invalid_configuration_stops_before_model_or_ledger_access(self):
        with TemporaryDirectory() as root:
            ledger = Path(root) / "job.sqlite3"
            for limit in ("4", "-1", "unbounded"):
                with patch.dict(os.environ, {"BRIEFGEN_REPAIR_LIMIT": limit}):
                    with self.assertRaises(ValueError):
                        claim(ledger, "brief", "change", 2)
                    with self.assertRaises(ValueError):
                        run(Path(root), self.fail, {}, {}, [])
                    with self.assertRaises(ValueError):
                        prepare(SimpleNamespace(web=True))
                    self.assertFalse(ledger.exists())

    def test_reduced_limit_and_idempotence(self):
        with TemporaryDirectory() as root:
            ledger = Path(root) / "job.sqlite3"
            with patch.dict(os.environ, {"BRIEFGEN_REPAIR_LIMIT": "1"}):
                self.assertEqual(claim(ledger, "first", "brief", 2), 1)
                self.assertIsNone(claim(ledger, "story", "return", 3))
                self.assertEqual(claim(ledger, "first", "brief", 2), 1)
            with patch.dict(os.environ, {"BRIEFGEN_REPAIR_LIMIT": "0"}):
                self.assertIsNone(claim(Path(root) / "separate.sqlite3", "first", "brief", 2))

    def test_shared_budget_and_resume(self):
        with TemporaryDirectory() as root:
            ledger = Path(root) / "job.sqlite3"
            self.assertEqual(claim(ledger, "first", "brief", 2), 1)
            self.assertEqual(claim(ledger, "first", "storyboard", 2), 2)
            self.assertEqual(claim(ledger, "upstream", "return-to-brief", 2), 3)
            self.assertIsNone(claim(ledger, "upstream", "brief", 2))
            self.assertEqual(claim(ledger, "upstream", "return-to-brief", 2), 3)

    def test_concurrent_operations_do_not_exceed_budget(self):
        with TemporaryDirectory() as root, ThreadPoolExecutor(max_workers=6) as workers:
            ledger = Path(root) / "job.sqlite3"
            tickets = workers.map(lambda n: claim(ledger, "first", f"operation-{n // 2}", 2), range(12))
            seen = list(tickets)
            self.assertEqual(sorted(n for n in seen if n is not None), [1, 1, 2, 2, 3, 3])

    def test_a_spent_ceiling_cannot_be_raised_in_a_later_process(self):
        with TemporaryDirectory() as root, patch.dict(os.environ, {"BRIEFGEN_REPAIR_LIMIT": "1"}):
            os.environ.pop(ENVIRONMENT_KEY, None)
            out = Path(root)
            budget = bind_budget(out)
            ledger = Path(budget["ledger"])
            self.assertEqual(evaluation_limit(), 1)
            self.assertEqual(claim(ledger, "brief", "revise", 2), 1)
            with patch.dict(os.environ, {"BRIEFGEN_REPAIR_LIMIT": "3"}):
                self.assertIsNone(claim(ledger, "story", "rewrite", 2))
                self.assertEqual(claim(ledger, "brief", "revise", 2), 1)
                with self.assertRaisesRegex(ValueError, "budget changed"):
                    bind_budget(out)
            with patch.dict(os.environ, {ENVIRONMENT_KEY: str(out / "another.sqlite3")}):
                with self.assertRaisesRegex(ValueError, "budget changed"):
                    repair_settings(out)
                with self.assertRaisesRegex(ValueError, "per-case"):
                    evaluation_limit()

    def test_handoff_carries_the_original_ledger_and_checks_its_prefix(self):
        with TemporaryDirectory() as root, patch.dict(os.environ, {"BRIEFGEN_REPAIR_LIMIT": "3"}):
            os.environ.pop(ENVIRONMENT_KEY, None)
            out = Path(root)
            settings = bind_budget(out)
            ledger = Path(settings["ledger"])
            self.assertEqual(claim(ledger, "brief", "revise", 2), 1)
            receipt = {"repair_budget": settings, "repair_history": ticket_history(settings)}
            save(out / "terminal.json", receipt)
            after = out / "handoff"
            after.mkdir()
            self.assertEqual(bind_budget(after, source=out, returning=True), settings)
            self.assertEqual(repair_settings(after), settings)
            self.assertEqual(claim(ledger, "next", "revise", 3), 2)
            verify_budget(settings, receipt)
            ledger.unlink()
            with self.assertRaisesRegex(ValueError, "prior tickets"):
                verify_budget(settings, receipt)
            self.assertFalse(ledger.exists())
            self.assertEqual(claim(ledger, "other", "revise", 2), 1)
            with self.assertRaisesRegex(ValueError, "prior tickets"):
                bind_budget(after, source=out, returning=True)

    def test_ticket_is_specific_to_the_stage_operation_and_attempt(self):
        with TemporaryDirectory() as root, patch.dict(os.environ, {"BRIEFGEN_REPAIR_LIMIT": "3"}):
            os.environ.pop(ENVIRONMENT_KEY, None)
            settings = bind_budget(Path(root))
            ledger = Path(settings["ledger"])
            job = ("story", "story_revision", 2)
            self.assertEqual(claim(ledger, *job), 1)
            self.assertEqual(claim(ledger, "other", "edit", 2), 2)
            self.assertEqual(claim(ledger, "story", "story_revision", 3), 3)
            receipt = {"repair_budget": settings, "repair_history": ticket_history(settings)}
            verify_budget(settings, receipt, charges=[(1, *job), (3, "story", "story_revision", 3)])
            for row in [(True, *job), (2, *job), (1, "other", *job[1:]), (1, "story", "edit", 2),
                        (1, "story", "story_revision", 3)]:
                with self.subTest(row=row), self.assertRaisesRegex(ValueError, "ticket"):
                    verify_budget(settings, receipt, charges=[row])
            with self.assertRaisesRegex(ValueError, "ticket"):
                verify_budget(settings, receipt, charges=[(3, "story", "story_revision", 3), (1, *job)])

    def test_public_web_receipt_survives_return_without_resetting_the_ledger(self):
        with TemporaryDirectory() as root, patch.dict(os.environ, {"BRIEFGEN_REPAIR_LIMIT": "1"}):
            os.environ.pop(ENVIRONMENT_KEY, None)
            os.environ.pop("BRIEFGEN_REVIEW_PROFILE", None)
            out = Path(root) / "brief"
            original = make_bundle(out, ("display", "fact", "What does it say?",
                                   "It reads 7.", "It reads 7.", "It reads 8.", "Record."), True)
            request = Path(root) / "request.json"
            save(request, original["request"])
            ledger = out / "repair-ledger.sqlite3"
            first = ["briefgen", "prepare", str(request), "--web", "--out", str(out)]
            with patch.object(sys, "argv", first), patch.object(cli, "prepare", return_value=original) as prepare_job, \
                    redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertEqual(claim(ledger, "brief", "revise", 2), 1)
                cli.main()
                receipt = read(out / "terminal.json")
                verify_budget(repair_settings(out), receipt)
                self.assertEqual(len(receipt["repair_history"]), 1)
                cli.main()
                prepare_job.assert_called_once()
                note = out / "support-01.json"
                save(note, {"support_notes": [], "open_gaps": ["Unrelated question"]})
                with self.assertRaises(SystemExit):
                    cli.main()
                note.unlink()
                for change in ({"BRIEFGEN_REPAIR_LIMIT": "3"}, {ENVIRONMENT_KEY: str(out / "other.sqlite")},
                               {"BRIEFGEN_REVIEW_PROFILE": "integrated"}):
                    with patch.dict(os.environ, change), self.assertRaises(SystemExit):
                        cli.main()
                self.assertEqual(receipt, read(out / "terminal.json"))
            rejection = out / "return.json"
            save(rejection, {"status": "brief_repair_required", "bundle_sha256": digest(original),
                             "findings": [{"kind": "test"}]})
            other = out / "next"

            def return_to_brief(args):
                self.assertEqual(repair_settings(args.out), receipt["repair_budget"])
                self.assertIsNone(claim(Path(repair_settings(args.out)["ledger"]), "second", "revise", 3))
                raise cli.Stop("resource_limit_reached", "shared content repair limit")

            args = [*first[:-1], str(other), "--prior-run", str(out), "--rejection", str(rejection)]
            with patch.object(sys, "argv", args), patch.object(cli, "prepare", side_effect=return_to_brief) as job, \
                    redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                save(note, {"support_notes": [], "open_gaps": ["Unrelated question"]})
                with self.assertRaises(SystemExit):
                    cli.main()
                job.assert_not_called()
                note.unlink()
                cli.main()
            self.assertEqual(read(other / "terminal.json")["status"], "resource_limit_reached")
            self.assertFalse((other / "repair-ledger.sqlite3").exists())

    def test_staged_wrapper_keeps_the_supplied_ledger(self):
        with TemporaryDirectory() as root:
            out = Path(root)
            ledger = out / "caller.sqlite3"
            args = SimpleNamespace(input=out / "input.json", out=out, text=False, lab=out)
            save(args.input, {"question": "Which reading?"})
            with patch.dict(os.environ, {ENVIRONMENT_KEY: str(ledger), "BRIEFGEN_REPAIR_LIMIT": "1"}), \
                    patch.object(staged_web_job, "candidate_configuration", return_value={"repair_limit": 1}), \
                    patch.object(staged_web_job, "process", return_value={"status": "interrupted"}) as launch, \
                    redirect_stdout(io.StringIO()):
                self.assertEqual(claim(ledger, "prior", "revise", 2), 1)
                staged_web_job.run(args)
                path = Path(launch.call_args.args[-1][ENVIRONMENT_KEY])
                self.assertEqual(path, ledger)
                self.assertIsNone(claim(path, "another", "revise", 2))
                self.assertEqual(read(out / "job-configuration.json")["repair_budget"], repair_settings(out))

    def test_staged_and_public_draft_resume_detect_a_changed_research_gap(self):
        with TemporaryDirectory() as root, patch.dict(os.environ, {}, clear=True):
            root = Path(root)
            source = root / "original"
            original = make_bundle(source, ("display", "fact", "What does it say?",
                                   "It reads 7.", "It reads 7.", "It reads 8.", "Record."), True)
            save(source / "content-brief-01.json", original["brief"])
            save(source / "research-assignment.json", original["assignment"])
            save(source / "evidence-01.json", original["evidence"])
            save(source / "support-01.json", {"support_notes": [], "open_gaps": []})
            args = SimpleNamespace(input=root / "original.json", out=root / "job", text=False, lab=root)
            save(args.input, original["request"])
            args.out.mkdir()
            command = ["briefgen", "prepare", str(args.input), "--web", "--draft-from", str(source),
                       "--out", str(root / "direct")]
            with patch.dict(os.environ, {"BRIEFGEN_REUSE_DRAFTS": str(root)}), \
                    patch.object(staged_web_job, "candidate_configuration", return_value={}), \
                    patch.object(staged_web_job, "process", return_value={"status": "interrupted"}) as stage, \
                    patch.object(sys, "argv", command), patch.object(cli, "prepare", side_effect=cli.Stop(
                        "captured", "offline test")) as direct, redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                staged_web_job.run(args)
                cli.main()
                cli.main()
                save(source / "support-01.json", {"support_notes": [], "open_gaps": ["Unrelated question"]})
                with self.assertRaisesRegex(SystemExit, "configuration changed"):
                    staged_web_job.run(args)
                with self.assertRaises(SystemExit):
                    cli.main()
                stage.assert_called_once()
                direct.assert_called_once()
