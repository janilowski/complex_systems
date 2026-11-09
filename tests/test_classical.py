import unittest

import numpy as np
from numpy.testing import assert_allclose, assert_array_equal

from opinionlab.models.baumann import baumann, contacts
from opinionlab.models.deffuant import deffuant
from opinionlab.models.hk import hk


class ClassicalTests(unittest.TestCase):
    def test_deffuant_uses_both_old_opinions(self):
        x = np.array([0.0, 1.0])
        assert_allclose(deffuant(x, [(0, 1)], 1.1, 0.25), [0.25, 0.75])
        assert_array_equal(x, [0.0, 1.0])

    def test_deffuant_is_sequential_and_strict(self):
        x = np.array([0.0, 0.5, 1.0])
        assert_allclose(deffuant(x, [(0, 1), (1, 2)], 1.1, 0.5), [0.25, 0.625, 0.625])
        assert_array_equal(deffuant(x, [(0, 1)], 0.5, 0.5), x)
        assert_array_equal(deffuant(x, [], 1.1, 0.5), x)

    def test_deffuant_preserves_mean_and_bounds(self):
        rng = np.random.default_rng(3)
        x = rng.uniform(-1, 1, 10)
        pairs = [rng.choice(len(x), 2, replace=False) for _ in range(100)]
        result = deffuant(x, pairs, 2.1, 0.3)
        self.assertAlmostEqual(result.mean(), x.mean())
        self.assertGreaterEqual(result.min(), x.min())
        self.assertLessEqual(result.max(), x.max())

    def test_hk_is_synchronous_and_includes_self(self):
        x = np.array([0.0, 0.25, 0.75])
        adjacency = np.ones((3, 3)) - np.eye(3)
        assert_allclose(hk(x, adjacency, 0.5), [0.125, 1 / 3, 0.5])
        assert_array_equal(x, [0.0, 0.25, 0.75])

    def test_hk_respects_graph_isolation_and_boundary(self):
        x = np.array([0.0, 0.5, 1.0])
        adjacency = np.array([[0, 1, 0], [1, 0, 0], [0, 0, 0]])
        assert_allclose(hk(x, adjacency, 0.5), [0.25, 0.25, 1.0])
        assert_array_equal(hk(x, adjacency, 0.49), x)
        assert_array_equal(hk(x, np.zeros((3, 3)), 2), x)

    def test_consensus_and_separated_groups(self):
        x = np.array([-1.0, 0.0, 1.0])
        pairs = [(0, 1), (1, 2), (0, 2)] * 50
        assert_allclose(deffuant(x, pairs, 2.1, 0.5), np.zeros(3), atol=1e-12)
        assert_allclose(hk(x, np.ones((3, 3)), 2), np.zeros(3))
        assert_array_equal(deffuant(x, pairs, 0.5, 0.5), x)
        assert_array_equal(hk(x, np.ones((3, 3)), 0.5), x)

    def test_contacts_have_correct_direction_and_reciprocity(self):
        x = np.array([-1.0, 0.0, 1.0])
        expected = np.array([[0, 0, 0], [1, 0, 0], [1, 0, 0]])
        for reciprocity in (0, 1):
            result = contacts(x, [1, 0, 0], np.random.default_rng(4), 2, 0, reciprocity, 1e-6)
            assert_array_equal(result, expected + reciprocity * expected.T)
        assert_array_equal(x, [-1.0, 0.0, 1.0])

    def test_contacts_handle_inactivity_and_equal_opinions(self):
        x = np.zeros(4)
        rng = np.random.default_rng(5)
        assert_array_equal(contacts(x, np.zeros(4), rng, 2, 3, 0.5, 1e-6), np.zeros((4, 4)))
        result = contacts(x, np.ones(4), rng, 2, 3, 0, 1e-6)
        assert_array_equal(np.diag(result), np.zeros(4))
        assert_array_equal(result.sum(axis=0), np.full(4, 2))
        self.assertTrue(np.isin(result, [0, 1]).all())

    def test_homophily_prefers_nearest_and_beta_zero_is_uniform(self):
        x = np.array([0.0, 1.0, 5.0, 20.0])
        for beta, nearest_min, nearest_max in ((0, 50, 110), (4, 235, 240)):
            rng = np.random.default_rng(7)
            counts = sum(contacts(x, [1, 0, 0, 0], rng, 1, beta, 0, 1e-6)[:, 0] for _ in range(240))
            self.assertGreaterEqual(counts[1], nearest_min)
            self.assertLessEqual(counts[1], nearest_max)
            self.assertEqual(counts.sum(), 240)

    def test_baumann_relaxes_without_contacts(self):
        initial = np.array([-2.0, 3.0])
        x = initial.copy()
        for _ in range(100):
            x = baumann(x, np.zeros((2, 2)), 4, 2, 0.01)
        assert_allclose(x, initial * np.exp(-1), atol=1e-9)
        assert_array_equal(initial, [-2.0, 3.0])

    def test_baumann_uses_incoming_influence_without_clipping(self):
        x = np.array([0.0, 2.0])
        adjacency = np.array([[0, 1], [0, 0]])
        result = baumann(x, adjacency, 10, 2, 0.1)
        self.assertGreater(result[0], 0)
        assert_allclose(result[1], 2 * np.exp(-0.1), atol=2e-7)
        self.assertGreater(result[1], 1)
        assert_array_equal(x, [0.0, 2.0])

    def test_baumann_step_refinement_on_fixed_network(self):
        adjacency = np.array([[0, 1], [1, 0]])
        solutions = []
        for steps in (5, 10, 100):
            x = np.array([-0.3, 0.7])
            for _ in range(steps):
                x = baumann(x, adjacency, 2, 1.5, 1 / steps)
            solutions.append(x)
        errors = [np.linalg.norm(x - solutions[2]) for x in solutions[:2]]
        self.assertLess(errors[1], errors[0] / 8)
        self.assertLess(errors[1], 1e-4)


if __name__ == "__main__":
    unittest.main()
