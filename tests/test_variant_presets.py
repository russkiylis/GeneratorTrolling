import json
from pathlib import Path
import unittest

from variants import ok_assignment, oscillator_assignment


class VariantPresetTests(unittest.TestCase):
    def test_collector_base_worksheet_and_example_agree(self):
        examples = json.loads((Path(__file__).resolve().parents[1] / "Варианты.example.json").read_text(encoding="utf-8"))
        row = next(row for row in examples if row.get("ok", {}).get("transistor") == "2Т971А")
        self.assertEqual(oscillator_assignment(1, " КТ326 ", 1000), row["ag"])
        self.assertIsNone(oscillator_assignment(1, "КТ326", 8000))

    def test_target_power_belongs_to_output_stage_in_demonstration_and_worksheet(self):
        examples = json.loads((Path(__file__).resolve().parents[1] / "Варианты.example.json").read_text(encoding="utf-8"))
        row = next(row for row in examples if row.get("ok", {}).get("transistor") == "2Т930Б")
        target = dict(transistor="БТ", lower_mhz=2.5, upper_mhz=30, power_w=60)
        self.assertEqual(ok_assignment(target), row["ok"])
        self.assertEqual(ok_assignment(row["ok"]), row["ok"])
        self.assertEqual(oscillator_assignment(2, "ГТ313", 2000), row["ag"])
        self.assertIsNone(row["bkf"]["power_w"])
        self.assertIsNone(ok_assignment(dict(target, transistor="ПТ")))
        self.assertIsNone(ok_assignment(dict(target, power_w=200)))
        self.assertEqual(ok_assignment(dict(row["ok"], power_w=59))["power_w"], 59)

    def test_tank_worksheet_maps_to_type_three_without_changing_clock_or_device(self):
        for raw in (3, 3.0, "3"):
            self.assertEqual(oscillator_assignment(raw, "кт306", 9000),
                             {"oscillator_type": 3, "transistor": "КТ306", "quartz_khz": 9000})
        self.assertEqual(oscillator_assignment(2, "КТ337", 750),
                         {"transistor": "КТ337", "quartz_khz": 750})
