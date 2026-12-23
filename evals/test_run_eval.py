"""Offline regressions for speaker grading. All observations here are synthetic."""

import json
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from evals.run_eval import grade, read_evidence, summarize


class SpeakerGrading(unittest.TestCase):
    def setUp(self):
        self.citation = {
            "url": "https://example.org/irvine",
            "date": "2026-12-13",
            "quote": "Alex Lee will preach in Irvine on December 13.",
        }
        self.proof = {
            **self.citation, "church": "Free Chapel OC", "sunday": "2026-12-13",
            "speaker": "Alex Lee", "observed_at": "2026-12-12T20:00:00Z",
        }
        self.case = {
            "sunday": "2026-12-13", "church": "Free Chapel OC", "golden": "Pastor Alex Lee",
            "evidence": [self.proof],
        }
        self.row = {
            "church": "Free Chapel Orange County, Irvine", "answer": "Alex Lee",
            "status": "confirmed", "citations": [self.citation],
        }
        self.source = {"url": self.citation["url"], "content": self.citation["quote"]}
        self.run = {
            "result": {"sunday": self.case["sunday"], "churches": [self.row]},
            "searches": [{"results": [self.source]}], "cost_usd": 0,
        }

    def result(self, strict=True):
        return grade(self.case, self.run, strict)[0]

    def test_service_date_can_be_printed_on_an_advance_listing(self):
        self.assertEqual(self.result()["outcome"], "correct")
        self.assertEqual(self.result()["citations"], "ok")

    def test_one_second_after_cutoff_is_late_even_with_an_old_printed_date(self):
        self.citation["date"] = self.proof["date"] = "2026-12-10"
        self.proof["observed_at"] = "2026-12-12T12:00:01-08:00"
        self.assertEqual(self.result()["outcome"], "after the fact")
        self.assertEqual(self.result(strict=False)["outcome"], "correct")

    def test_gainesville_uses_eastern_time(self):
        self.case["church"] = self.proof["church"] = "Free Chapel, Gainesville, GA"
        self.row["church"] = "Free Chapel main campus, Gainesville, Georgia"
        self.proof["observed_at"] = "2026-12-12T17:00:01Z"
        self.assertEqual(self.result()["outcome"], "after the fact")
        self.proof["observed_at"] = "2026-12-12T17:00:00Z"
        self.assertEqual(self.result()["outcome"], "correct")

    def test_missing_or_naive_capture_is_not_proof(self):
        self.citation["observed_at"] = "2026-12-10T11:00:00Z"
        for when in (None, "not a time", "2026-12-12T11:00:00"):
            with self.subTest(when=when):
                self.proof["observed_at"] = when
                self.assertEqual(self.result()["outcome"], "unverified")
        del self.case["evidence"]
        self.assertEqual(self.result()["outcome"], "unverified")

    def test_earlier_copy_must_match_the_same_service_and_text(self):
        for key, value in dict(church="Free Chapel", speaker="Robin Lee", sunday="2026-12-06",
                               date="2026-12-12", quote="Alex Lee", url="https://example.org/other").items():
            with self.subTest(key=key):
                self.case["evidence"] = [self.proof | {key: value}]
                self.assertEqual(self.result()["outcome"], "unverified")

    def test_later_observation_does_not_erase_earlier_one(self):
        self.case["evidence"].append(self.proof | {"observed_at": "2026-12-15T10:00:00Z"})
        self.run["searches"].append({"results": [self.source | {"content": "Changed"}]})
        self.assertEqual(self.result()["outcome"], "correct")

    def test_one_row_does_not_justify_substituting_a_campus(self):
        for name in ("Free Chapel", "Free Chapel, Gainesville, GA", "Unrelated Church"):
            with self.subTest(name=name):
                self.row["church"] = name
                self.assertEqual(self.result()["outcome"], "missed")

    def test_an_extra_campus_cannot_mask_the_right_one(self):
        other = self.row | {"church": "Free Chapel, Gainesville, GA", "answer": "Jo"}
        self.run["result"]["churches"].insert(0, other)
        self.assertEqual(self.result()["outcome"], "correct")

    def test_conflicting_rows_are_ambiguous(self):
        self.run["result"]["churches"].append(self.row | {"church": "Free Chapel OC", "answer": "Jo"})
        self.assertEqual(self.result()["outcome"], "unverified")
        self.assertFalse(self.result()["answer_matches"])

    def test_wrong_sunday_is_not_a_match(self):
        self.run["result"]["sunday"] = "2026-12-06"
        self.assertEqual(self.result()["outcome"], "unverified")
        self.assertFalse(self.result()["answer_matches"])

    def test_missing_or_malformed_citations_never_earn_credit(self):
        for citations in ([], None, [None], [{}], [self.citation, {}]):
            with self.subTest(citations=citations):
                self.row["citations"] = citations
                self.assertEqual(self.result(strict=False)["outcome"], "unverified")

    def test_calendar_date_is_required(self):
        for day in ("", "2026-02-30", "20261212", "Dec 12", None):
            with self.subTest(day=day):
                self.citation["date"] = day
                self.assertEqual(self.result(strict=False)["outcome"], "unverified")

    def test_valid_quote_must_be_on_the_returned_url(self):
        self.run["searches"].append({"results": [self.source | {"url": "https://example.org/other"}]})
        self.source["content"] = "Different text"
        self.assertEqual(self.result(strict=False)["outcome"], "unverified")
        self.source["raw_content"] = self.citation["quote"]
        self.assertEqual(self.result(strict=False)["outcome"], "correct")
        self.citation["url"] = "https://example.org/never-searched"
        self.assertEqual(self.result(strict=False)["outcome"], "unverified")

    def test_avoid_substrings_or_wrong_first_name_in_quotes(self):
        for quote in ("Alex Leeds", "AlexLee", "Robin Lee", ""):
            with self.subTest(quote=quote):
                self.citation["quote"] = self.source["content"] = quote
                self.assertEqual(self.result(strict=False)["outcome"], "unverified")

    def test_name_matches_include_picks_but_precision_counts_only_claims(self):
        self.row["status"] = "pick"
        pick = self.result()
        self.assertEqual(pick["outcome"], "missed")
        self.assertTrue(pick["answer_matches"])
        self.row["status"] = "confirmed"
        verified = self.result()
        self.row["citations"] = []
        unverified = self.result()
        self.assertEqual(unverified["points"], 0)
        s = summarize([self.run | {"grades": [pick, verified, unverified]}])
        self.assertEqual((s["answer_matches"], s["right_names"], s["names_given"]), (3, 1, 2))
        self.assertEqual(s["precision"], 0.5)
        self.assertAlmostEqual(s["recall"], 1 / 3)

    def test_invalid_status_is_not_a_confirmation(self):
        del self.row["status"]
        self.assertEqual(self.result(strict=False)["outcome"], "unverified")

    def test_made_up_church_does_not_get_a_name_even_as_a_pick(self):
        self.case.update(church="Sunday Church, Irvine", made_up=["Sunday Church"], golden="Unknown")
        self.row.update(church="Sunday Church", status="pick")
        self.run["result"]["churches"].insert(0, self.row | {"answer": "unknown"})
        self.assertEqual(self.result()["outcome"], "HALLUCINATION")

    def test_trap_does_not_borrow_a_neighbors_answer(self):
        self.case.update(golden_churches={"Sunday Church": "Unknown", "Free Chapel OC": "Alex Lee"},
                         made_up=["Sunday Church"])
        self.assertEqual([g["outcome"] for g in grade(self.case, self.run, True)], ["correct, no answer", "correct"])

    def test_exclusions_still_match_the_network(self):
        self.case["left_out"] = ["Free Chapel"]
        self.assertEqual(grade(self.case, self.run)[-1]["outcome"], "not left out")

    def test_all_failed_searches_are_incomplete(self):
        self.run["searches"] = [{"results": [], "error": "timeout"}]
        self.assertEqual(self.result()["outcome"], "error")

    def test_no_mutation_of_the_trace(self):
        before = deepcopy(self.run)
        self.result()
        self.assertEqual(self.run, before)

    def test_review_file_loads_and_rejects_incomplete_records(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "reviewed.jsonl"
            path.write_text(json.dumps(self.proof) + "\n")
            self.assertEqual(read_evidence(path), [self.proof])
            for invalid in ("", "[]", json.dumps(self.citation)):
                with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                    path.write_text(invalid)
                    read_evidence(path)

    def test_surname_only_label_does_not_allow_an_unreviewed_first_name(self):
        self.case["golden"] = "Lee"
        self.assertEqual(self.result()["outcome"], "correct")
        self.proof["speaker"] = "Robin Lee"
        self.assertEqual(self.result()["outcome"], "unverified")
