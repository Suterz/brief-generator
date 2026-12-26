import json
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from briefgen import browser, web
from briefgen.arithmetic import calculate, search_dependency
from briefgen.contracts import check_equation, equation_text, verify_snapshots
from briefgen.workflow import Stop


class PublicWebTests(unittest.TestCase):
    def test_bad_expressions_are_recoverable_checker_failures(self):
        with self.assertRaisesRegex(ValueError, "invalid arithmetic"):
            calculate("50 +")

    def test_staged_integer_power_notation_uses_exact_arithmetic(self):
        self.assertEqual(check_equation("30^2", "900", allow_powers=True), "30^2")
        with self.assertRaisesRegex(ValueError, "result disagree"):
            check_equation("30^2", "901", allow_powers=True)
        with self.assertRaisesRegex(ValueError, "bounded integer exponent"):
            check_equation("30^100", "1", allow_powers=True)

    def test_rounded_power_respects_the_extent_of_the_exponent(self):
        for expression, result in (("10^(1.44*2)", "≈758.6"), ("10**(1.44×2)", "≈ 7.6e2"),
                                   ("2^(-1/2)", "≈0.7071"), ("2^0.5", "≈1.414")):
            with self.subTest(expression=expression):
                self.assertEqual(check_equation(expression, result, allow_powers=True), expression)
                self.assertEqual(equation_text(expression, result), expression + " ≈ " + result[1:].strip())
        for expression, result in (("10^1.44*2", "≈758.6"), ("10^2+1", "≈1000"), ("10××2", "≈100"),
                                   ("10^2 # + 1", "≈100"), ("10^(1.44*2)", "≈758.5"),
                                   ("10^1.44*2≈758.6", "758.6"), ("2^0.5", "1.414")):
            with self.subTest(expression=expression), self.assertRaises(ValueError):
                check_equation(expression, result, allow_powers=True)
        self.assertEqual(equation_text("2^0.5 ≈ 1.414", "1.414"), "2^0.5 ≈ 1.414")
        self.assertEqual(equation_text("3/8", "0.375"), "3/8 = 0.375")
        self.assertEqual(check_equation("10^2+1", "101", allow_powers=True), "10^2+1")

    def test_undefined_arithmetic_is_a_recoverable_error(self):
        for expression, result in (("10/(1-1)", "1"), ("0^-1", "0"),
                                   ("10^(1/0)", "≈2"), ("5*10", "1/0")):
            with self.subTest(expression=expression), self.assertRaisesRegex(ValueError, "divide by zero"):
                check_equation(expression, result, allow_powers=True)
        self.assertIsNone(search_dependency("1/(x-1)", "x", "determined_by"))
        for literal in ("1e-500", "1e1_000"):
            with self.assertRaisesRegex(ValueError, "numeric size limit"):
                calculate(literal)

    def test_search_accepts_public_query_within_declared_argument_limit(self):
        query = "tree ring " * 19
        request = {"question": "What happens?", "objective": "Explain the rule",
                   "audience": "Beginners", "scope": [], "material": []}
        assignment = {"searches": ["public rule"], "requirements": []}
        result = {"provider": "test", "admitted": [{"url": "https://example.org/rule", "title": "Rule", "snippet": ""}]}
        search_again = {"action": "search", "value": query, "keep": [], "open_gaps": []}
        finish = {"action": "finish_and_write", "value": "End replay.", "keep": [], "open_gaps": []}
        plans = iter((search_again, search_again, finish))
        seen = []

        def choose(_name, _skill, packet, _schema, _tokens):
            seen.append(packet["recent_observation"])
            return next(plans)

        with TemporaryDirectory() as folder, patch.object(browser, "search", return_value=result) as search:
            browser.research(Path(folder), choose, request, assignment, 1, [])
            self.assertEqual([item.args for item in search.call_args_list], [("public rule", "web"), (query, "web")])
            self.assertTrue(seen[-1]["already_observed"])
            self.assertIsNone(seen[-1]["error"])

    def test_missing_open_id_returns_ranked_ids_and_titles(self):
        request = {"question": "What happens?", "objective": "Explain the rule",
                   "audience": "Beginners", "scope": [], "material": []}
        assignment = {"searches": ["public rule"], "requirements": []}
        result = {"provider": "test", "admitted": [
            {"url": f"https://example.org/{n}", "title": f"Rule {n}", "snippet": ""}
            for n in range(10)]}
        requests = iter(("open", "finish_and_write"))
        seen = []

        def choose(_name, _skill, packet, _schema, _tokens):
            seen.append(packet["recent_observation"])
            return {"action": next(requests), "value": "Open the report.", "keep": [], "open_gaps": []}

        with TemporaryDirectory() as folder, patch.object(browser, "search", return_value=result), \
                patch.object(browser, "open_page") as open_page:
            browser.research(Path(folder), choose, request, assignment, 1, [])
            open_page.assert_not_called()
            self.assertEqual(seen[-1]["available_hits"][1],
                             {"id": "h2", "title": "Rule 1", "url": "https://example.org/1"})

    def test_same_rejected_read_checkpoints_without_a_new_inference(self):
        request = {"question": "What happens?", "objective": "Explain the rule",
                   "audience": "Beginners", "scope": [], "material": []}
        assignment = {"searches": ["public rule"], "requirements": []}
        command = {"action": "read", "value": "Read the source", "keep": [], "open_gaps": []}
        search = {"provider": "test", "admitted": []}
        with TemporaryDirectory() as directory, patch.object(browser, "search", return_value=search), \
                patch.object(browser, "open_page") as open_page:
            calls = []

            def call(name, _skill, _packet, _schema, _tokens):
                calls.append(name)
                return command

            with self.assertRaises(Stop) as stopped:
                browser.research(Path(directory), call, request, assignment, 1, [])
            self.assertEqual(stopped.exception.status, "interrupted")
            self.assertEqual(len(calls), 2)
            open_page.assert_not_called()
            receipt = json.loads((Path(directory) / "research-interruption-01.json").read_text())
            self.assertEqual(receipt["action"], command)
            self.assertEqual(receipt["observation"]["available_document_ids"], [])
            self.assertEqual(receipt["model_call"], calls[-1])

    def test_interruption_with_a_keep_names_the_browser_call(self):
        request = {"question": "What happens?", "objective": "Explain the rule",
                   "audience": "Beginners", "scope": [], "material": []}
        assignment = {"searches": ["public rule"], "requirements": [{"id": "rule", "question": "Which?"}]}
        mark = {"section": "d3-1.2", "requirements": ["rule"], "claim": "A rule.", "rationale": "The rule."}
        command = {"action": "read", "value": "Read d3-1.2", "keep": [mark], "open_gaps": []}
        with TemporaryDirectory() as directory, patch.object(browser, "search",
                return_value={"provider": "test", "admitted": []}):
            out = Path(directory)
            with self.assertRaises(Stop):
                browser.research(out, lambda *_: command, request, assignment, 4, [])
            receipt = json.loads((out / "research-interruption-04.json").read_text())
            self.assertEqual(receipt["model_call"], "browse-04-02")
            self.assertEqual(receipt["action"]["keep"], [mark])

    def test_arithmetic_return_names_exact_value_for_a_rounded_decimal(self):
        expression = "444 / 495 * 100"
        self.assertEqual(check_equation(expression, "2960/33"), expression)
        for value in ("89.6969696969697", "90"):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "exact value is 2960/33"):
                check_equation(expression, value)
    def test_disallowed_url_and_rebinding_addresses(self):
        for url in ("http://example.org/", "file:///etc/passwd", "https://user@example.org/",
                    "https://example.org:8000/", "https://example.org\\@localhost/"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                web.public_url(url)
        answers = [(socket.AF_INET, socket.SOCK_STREAM, 0, "", (address, 443))
                   for address in ("1.1.1.1", "127.0.0.1")]
        with patch.object(web.socket, "getaddrinfo", return_value=answers), self.assertRaises(ValueError):
            web.public_addresses("example.org")

    def test_search_parser_returns_a_result_not_a_tracking_url(self):
        parser = web.SearchResults()
        parser.feed('<a class="result-link" href="//duckduckgo.com/l/?uddg='
                    'https%3A%2F%2Fexample.org%2Fx">Authority</a>'
                    '<td class="result-snippet">A <b>complete</b> definition.</td>')
        self.assertEqual(parser.rows, [{"url": "https://example.org/x", "title": "Authority",
                                        "snippet": "A complete definition."}])

    def test_article_keeps_inline_conditions_and_offsets(self):
        parser = web.Article()
        parser.feed("<p>The rule applies <em>unless</em> the following case holds.</p>"
                    "<ul><li>Condition A.</li><li>Exception B.</li></ul>")
        text = "".join(parser.parts)
        self.assertIn("applies unless the following", text)
        self.assertEqual("".join(text[a:b] for a, b in web.sections(text, 28)), text)

    def test_web_section_ids_avoid_caller_material_before_the_browser_shows_them(self):
        from hashlib import sha256

        text = "The strip is measured from the zero mark."
        url = "https://example.org/ruler"
        checksum = sha256(text.encode()).hexdigest()
        page = {"page": url, "text": text, "publisher": "Example", "retrieved": "2026-12-01",
                "links": {}, "sha256": checksum}
        request = {"question": "Where to start?", "objective": "Read the ruler.", "audience": "Students",
                   "scope": [], "material": [{"status": "lead", "id": "d1-1-1", "text": "Check the ruler."},
                                              {"status": "uncertain", "id": "d2-1-1", "text": "Old reading."}]}
        assignment = {"searches": ["ruler"], "requirements": [{"id": "rule", "question": "Where to start?"}]}
        hits = {"provider": "offline", "admitted": [{"url": url, "title": "Ruler", "snippet": "scale"}]}

        def choose(name, _, packet, *rest):
            observation = packet["recent_observation"]
            if "saved_documents" in observation:
                self.assertEqual(observation["saved_documents"][0]["id"], "d2-2")
                return {"action": "read", "value": "d2-2", "keep": [], "open_gaps": []}
            if "sections" not in observation:
                return {"action": "open", "value": "h1", "keep": [], "open_gaps": []}
            section = observation["sections"][0]["section"]
            self.assertIn(section, {"d1-2.1", "d2-2.1"})
            return {"action": "finish_and_write", "value": "Located.", "open_gaps": [], "keep": [
                {"section": section, "requirements": ["rule"], "claim": text, "rationale": "The origin."}]}

        with TemporaryDirectory() as folder, patch.object(browser, "search", return_value=hits), \
                patch.object(browser, "open_page", return_value=page) as fetch:
            out = Path(folder)
            (out / "retrieval").mkdir()
            (out / "retrieval" / f"{checksum}.raw").write_text(text)
            first = browser.research(out, choose, request, assignment, 1, [])
            self.assertEqual(first["passages"][0]["id"], "d1-2-1")
            resumed = browser.research(out, choose, request, assignment, 2, [], prior=first)
            self.assertEqual(first, resumed)
            fetch.assert_called_once()
            self.assertEqual(json.loads((out / "support-02.json").read_text())["support_notes"][0]["section"],
                             "d1-2.1")

    def test_empty_search_reformulates_then_reads_real_snapshot(self):
        text = "An educational rule with a complete exception. " * 12
        from hashlib import sha256

        raw = text.encode()
        body = {"page": "https://example.org/lesson", "text": text, "publisher": "Example",
                "retrieved": "2026-12-01", "links": {}, "sha256": sha256(raw).hexdigest()}
        plans = iter(({"action": "search", "value": "a different query", "keep": [], "open_gaps": []},
                      {"action": "open", "value": "Open the chosen source (h1).", "keep": [], "open_gaps": []},
                      {"action": "read", "value": "Read the opened document.", "open_gaps": [], "keep": [{
                          "section": "d1-1", "requirements": ["rule"], "claim": "Premature keep.",
                          "rationale": "Not a viewed section ID."}]},
                      {"action": "finish_and_write", "value": "The source states the applicable rule.",
                       "open_gaps": ["Optional historical detail"], "keep": [{
                          "section": "d1-1.1", "requirements": ["rule"], "claim": "The rule has an exception.",
                          "rationale": "The passage states the exception."}]}))
        lead = {"url": body["page"], "title": "Lesson", "snippet": "rule"}

        def search(query, provider):
            return {"provider": provider, "admitted": [lead] if query == "a different query" else []}

        def fetch(url, store):
            self.assertEqual(url, body["page"])
            (store / f"{body['sha256']}.raw").write_bytes(raw)
            return body

        with TemporaryDirectory() as folder, patch.object(browser, "search", search), patch.object(
                browser, "open_page", fetch):
            out = Path(folder)
            request = {"question": "What is the rule?", "objective": "Learn the exception",
                       "audience": "Students", "scope": [], "material": []}
            assignment = {"searches": ["no results"], "requirements": [
                {"id": "rule", "question": "What changes?"}, {"id": "other", "question": "What is the history?"}]}
            def act(name, _, packet, *rest):
                if name.endswith("-04"):
                    observation = packet["recent_observation"]
                    self.assertEqual(observation["rejected_keeps"], ["d1-1"])
                    self.assertEqual(observation["sections"][0]["text"], text)
                return next(plans)

            pack = browser.research(out, act, request, assignment, 1, [])
            self.assertEqual(pack["passages"][0]["quote"], text)
            self.assertEqual(pack["passages"][0]["requirements"], ["rule"])
            self.assertEqual(json.loads((out / "support-01.json").read_text())["unmapped"], ["other"])
            self.assertEqual(json.loads((out / "support-01.json").read_text())["open_gaps"],
                             ["Optional historical detail"])
            verify_snapshots(pack, out / "retrieval")
            self.assertEqual(json.loads((out / "retrieval/r1-04.json").read_text())["action"], "document")
