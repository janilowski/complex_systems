import unittest

import numpy as np

from opinionlab.analysis.metrics import measure, summarize


class OpinionMetricsTests(unittest.TestCase):
    def test_reference_distributions(self):
        for counts, regime, groups in (
            ([0, 0, 0, 0, 20], "consensus", 1),
            ([10, 0, 0, 0, 10], "polarization", 2),
            ([6, 0, 8, 0, 6], "fragmentation", 3),
            ([4, 4, 4, 4, 4], "fragmentation", 5),
            ([0, 0, 8, 0, 12], "two_groups", 2),
            ([0, 0, 19, 1, 0], "near_consensus", 1),
            ([0, 0, 19, 0, 1], "ambiguous", 1),
        ):
            with self.subTest(counts=counts):
                bins = np.repeat(np.arange(-2, 3), counts)
                result = summarize(np.tile(bins, (6, 1)))
                self.assertEqual(result["regime"], regime)
                self.assertEqual(result["consensus_bin"], 2 if regime == "consensus" else None)
                self.assertEqual(measure(bins)["group_count"], groups)

    def test_histogram_peaks_and_distances(self):
        for counts, peaks in (([4, 4, 4, 4, 4], False), ([1, 9, 9, 1, 0], False),
                              ([5, 5, 0, 5, 5], True)):
            with self.subTest(counts=counts):
                self.assertEqual(measure(np.repeat(np.arange(-2, 3), counts))["bimodal"], peaks)
        self.assertIsNone(measure(np.arange(-2, 3))["dominant_gap"])
        metrics = measure(np.array([-2, -2, -2, 1]))
        self.assertEqual((metrics["dominant_gap"], metrics["camp_gap"]), (1.5, 1.5))

    def test_stability_uses_agent_changes_and_five_transitions(self):
        history = np.zeros((6, 20), dtype=int)
        history[1::2, 0] = 1  # One adjacent move reaches both stability limits exactly.
        self.assertIsNone(summarize(history[:-1])["stable"])
        self.assertTrue(summarize(history)["stable"])

        history[:, :2] = [-2, 2]
        history[-1, :2] = [2, -2]  # Same histogram, two agents exchanged opinions.
        self.assertFalse(summarize(history)["stable"])

    def test_group_and_polarization_cutoffs(self):
        bins = np.repeat(np.arange(-2, 3), [1, 2, 17, 0, 0])
        result = summarize(np.tile(bins, (6, 1)))
        self.assertEqual(result["regime"], "two_groups")
        self.assertEqual(result["sensitivity"]["group_share_05"], {"regime": "fragmentation", "group_count": 3})
        self.assertEqual(result["sensitivity"]["group_share_15"], {"regime": "ambiguous", "group_count": 1})

        bins = np.repeat(np.arange(-2, 3), [3, 4, 2, 3, 8])
        metrics = measure(bins)
        self.assertAlmostEqual(metrics["mean"], 0.225)
        self.assertAlmostEqual(metrics["variance"], 0.586875)
        self.assertEqual(metrics["share_0"], 0.1)
        result = summarize(np.tile(bins, (6, 1)))
        self.assertEqual(result["regime"], "polarization")
        self.assertEqual(result["sensitivity"]["neutral_cap_05"]["regime"], "fragmentation")
        self.assertEqual(result["sensitivity"]["neutral_cap_15"]["regime"], "polarization")
