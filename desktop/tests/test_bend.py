"""Signed sensor-to-display regression checks, independent of Qt."""
import math
import unittest

from posturepal.domain import spine_points
from posturepal.firmware import FirmwareCodec, Reading


class BendTests(unittest.TestCase):
    def test_signed_sensor_anchor_tangents_and_segment_lengths(self):
        neutral = spine_points(0, 0)
        for upper, lower, base in [(20, 10, 0), (-20, -10, 0), (15, 10, -40), (-15, -10, 40)]:
            points = spine_points(upper, lower, base)
            for index, expected in [(0, base), (10, base + lower), (22, base + lower + upper)]:
                def tangent(chain):
                    a, b = chain[index:index + 2]
                    return math.degrees(math.atan2(b[2] - a[2], b[1] - a[1]))
                self.assertAlmostEqual(tangent(points) - tangent(neutral), expected)
            for i in range(23):
                self.assertAlmostEqual(math.dist(points[i], points[i+1]),
                                       math.dist(neutral[i], neutral[i+1]))

    def test_forward_and_backward_common_lean(self):
        neutral = spine_points(0, 0)
        self.assertGreater(spine_points(0, 0, 25)[-1][2], neutral[-1][2])
        self.assertLess(spine_points(0, 0, -25)[-1][2], neutral[-1][2])
        # Backward lean must remain backward even with positive regional bends.
        self.assertLess(spine_points(10, 5, -30)[-1][2], neutral[-1][2])

    def test_extended_reading_fragmentation_and_legacy_fallback(self):
        wire = b'upper_deg=10.00 lower_deg=5.00 buzz=0 base_deg=-30.00\r\n'
        for split in range(len(wire) + 1):
            codec = FirmwareCodec()
            events = codec.feed(wire[:split], 1) + codec.feed(wire[split:], 2)
            readings = [event for event in events if isinstance(event, Reading)]
            self.assertEqual(len(readings), 1)
            self.assertEqual((readings[0].upper, readings[0].lower, readings[0].base_deg), (10, 5, -30))
        self.assertIsNone(FirmwareCodec.parse('upper_deg=1 lower_deg=-2 buzz=0', 1).base_deg)
        for invalid in ['181', '-181', 'nan']:
            with self.assertRaises(ValueError):
                FirmwareCodec.parse(f'upper_deg=1 lower_deg=2 buzz=0 base_deg={invalid}', 1)
