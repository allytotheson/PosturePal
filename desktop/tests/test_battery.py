import unittest
from posturepal.firmware import FirmwareCodec, Battery

class BatteryTests(unittest.TestCase):
    def test_voltage_and_estimate(self):
        value = FirmwareCodec.parse("BATTERY voltage=3.800", 0)
        self.assertEqual(value, Battery(3.8))
        self.assertEqual(value.percent, 40)
        self.assertEqual(Battery(4.3).percent, 100)
        self.assertEqual(Battery(2.8).percent, 0)

    def test_invalid(self):
        for line in ["BATTERY voltage=nan", "BATTERY voltage=0.000", "BATTERY voltage=7.200"]:
            with self.assertRaises(ValueError):
                FirmwareCodec.parse(line, 0)

    def test_fragmented(self):
        codec = FirmwareCodec()
        self.assertEqual(codec.feed(b"BATTERY volt", 0), [])
        self.assertIn(Battery(4.1), codec.feed(b"age=4.100\n", 1))
