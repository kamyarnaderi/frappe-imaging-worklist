import unittest
from dataclasses import replace

from imaging_worklist import Acquisition, Evidence, WorklistError, reconcile
from imaging_worklist.__main__ import demo, metadata


class WorklistTests(unittest.TestCase):
    def setUp(self):
        self.order, self.source, self.evidence = demo()

    def test_inclusive_frame_limit(self):
        for frame in [1, 12]:
            self.assertEqual(
                reconcile(self.order, self.source, replace(self.evidence, frame=frame)),
                "Ready for review",
            )

    def test_order_mismatch(self):
        for values in [
            {"ticket": "DEMO-0002"},
            {"modality": "MR"},
            {"study_uid": "2.25.111"},
        ]:
            with self.subTest(values=values), self.assertRaises(WorklistError):
                reconcile(replace(self.order, **values), self.source, self.evidence)

    def test_wrong_reference(self):
        for values in [
            {"frame": 0},
            {"frame": 13},
            {"frame": True},
            {"series_uid": "2.25.888"},
            {"instance_uid": "2.25.888"},
        ]:
            with self.subTest(values=values), self.assertRaises(WorklistError):
                reconcile(self.order, self.source, replace(self.evidence, **values))

    def test_second_series_in_same_study(self):
        second = Acquisition.from_metadata(metadata() | {
            "0020000E": {"vr": "UI", "Value": ["2.25.104"]},
            "00080018": {"vr": "UI", "Value": ["2.25.105"]},
        })
        self.assertEqual(second.ticket, self.source.ticket)
        self.assertEqual(second.source.study_uid, self.source.source.study_uid)
        self.assertEqual(second.source.frame_count, self.source.source.frame_count)
        self.assertEqual(reconcile(self.order, self.source, self.evidence), "Ready for review")
        evidence = Evidence("2.25.104", "2.25.105", 12)
        self.assertEqual(reconcile(self.order, second, evidence), "Ready for review")
        with self.assertRaisesRegex(WorklistError, r"^Series mismatch\.$"):
            reconcile(self.order, second, replace(evidence, series_uid=self.source.source.series_uid))

    def test_missing_frame_count_defaults_to_single(self):
        data = metadata()
        del data["00280008"]
        self.assertEqual(Acquisition.from_metadata(data).source.frame_count, 1)

    def test_strict_metadata(self):
        for key in [
            "00080050",
            "00080060",
            "00080018",
            "0020000D",
            "0020000E",
            "00280008",
        ]:
            for bad in [
                None,
                {"vr": "SH", "Value": ["DEMO-0001", "DEMO-0002"]},
                {"vr": "CS", "BulkDataURI": "unused"},
            ]:
                with self.subTest(key=key), self.assertRaises(WorklistError):
                    Acquisition.from_metadata(metadata() | {key: bad})

    def test_unrelated_fields_not_retained(self):
        data = metadata() | {"extra": "DEMO-MARKER"}
        self.assertNotIn("DEMO-MARKER", repr(Acquisition.from_metadata(data)))

    def test_invalid_ticket_does_not_echo(self):
        with self.assertRaises(WorklistError) as e:
            replace(self.order, ticket="DEMO-MARKER")
        self.assertNotIn("MARKER", str(e.exception))
