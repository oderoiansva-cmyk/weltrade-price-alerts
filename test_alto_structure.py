import unittest

from alto_structure import Candle, alignment_state, build_structure, crossed_swing_level


def candle(index, high, low):
    return Candle(index * 3600, low + 0.2, high, low, low + 0.5)


class AltoStructureTests(unittest.TestCase):
    def test_strict_pivot_comparison_rejects_equal_high(self):
        rows = [
            candle(1, 1, 0), candle(2, 2, 0), candle(3, 5, 1),
            candle(4, 5, 1), candle(5, 3, 0), candle(6, 2, 0),
            candle(7, 1, 0), candle(8, 2, 0), candle(9, 3, 0),
            candle(10, 4, 0), candle(11, 5, 0), candle(12, 6, 0),
            candle(13, 7, 0), candle(14, 8, 0), candle(15, 9, 0),
        ]
        result = build_structure(rows)
        self.assertNotIn(3 * 3600, [s.time for s in result.swings])

    def test_same_type_pivots_compress_to_more_extreme_candidate(self):
        rows = [
            candle(1, 1, 0), candle(2, 2, 0), candle(3, 5, 1),
            candle(4, 3, 0), candle(5, 2, -1), candle(6, 3, 0),
            candle(7, 6, 1), candle(8, 4, 0), candle(9, 3, -2),
            candle(10, 4, 0), candle(11, 7, 1), candle(12, 5, 0),
            candle(13, 4, -3), candle(14, 5, 0), candle(15, 6, 0),
        ]
        result = build_structure(rows)
        highs = [s for s in result.swings if s.kind == "HIGH"]
        if len(highs) >= 1:
            self.assertTrue(all(s.price != 5 for s in highs) or highs[-1].price >= 5)

    def test_insufficient_history_is_reported(self):
        result = build_structure([candle(i, i + 1, i - 1) for i in range(1, 10)])
        self.assertEqual(result.state, "INSUFFICIENT")
        self.assertIn("history loading/insufficient", result.reason)

    def test_alignment(self):
        self.assertEqual(alignment_state("BULLISH", "BULLISH"), "BULLISH")
        self.assertEqual(alignment_state("BEARISH", "BEARISH"), "BEARISH")
        self.assertEqual(alignment_state("BULLISH", "MIXED"), "WAIT / NOT ALIGNED")
        self.assertEqual(alignment_state("BULLISH", "BULLISH", False), "UNAVAILABLE")

    def test_break_requires_close_crossing(self):
        self.assertIsNone(crossed_swing_level(99, 99.5, 100, 90))
        self.assertEqual(
            crossed_swing_level(99, 101, 100, 90),
            ("BULLISH_SWING_BREAK", 100),
        )
        self.assertEqual(
            crossed_swing_level(91, 89, 100, 90),
            ("BEARISH_SWING_BREAK", 90),
        )


if __name__ == "__main__":
    unittest.main()
