import unittest
from datetime import datetime, timedelta, timezone

from lead_time_planner import Operation, schedule


class LeadTimePlannerTests(unittest.TestCase):
    def setUp(self):
        self.start = datetime(2026, 12, 2, 14, tzinfo=timezone.utc)

    def test_parallel_operations_and_critical_path(self):
        ops = [
            Operation("A", 2, resource="r1"),
            Operation("B", 3, resource="r2"),
            Operation("C", 1, ("A", "B"), resource="r3"),
        ]
        plan = schedule(ops, {}, self.start)
        self.assertEqual(plan.lead_time_hours, 4)
        self.assertEqual(plan.critical_path, ["B", "C"])

    def test_material_available_later_does_not_block_independent_work(self):
        ops = [
            Operation("A", 2, materials=("CPU",), resource="r1"),
            Operation("B", 1, materials=("GPU",), resource="r2"),
            Operation("C", 1, ("A", "B"), resource="r3"),
        ]
        available = {"CPU": self.start, "GPU": self.start + timedelta(hours=5)}
        plan = schedule(ops, available, self.start)
        self.assertEqual(plan.operations["A"].end, self.start + timedelta(hours=2))
        self.assertEqual(plan.operations["B"].start, self.start + timedelta(hours=5))
        self.assertEqual(plan.lead_time_hours, 7)

    def test_cycle_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "ciclo"):
            schedule([Operation("A", 1, ("B",)), Operation("B", 1, ("A",))], {}, self.start)

    def test_invalid_duration_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Duración"):
            schedule([Operation("A", 0)], {}, self.start)

    def test_missing_material_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Materiales"):
            schedule([Operation("A", 1, materials=("GPU",))], {}, self.start)

    def test_kpis(self):
        plan = schedule([Operation("A", 2)], {}, self.start)
        self.assertEqual(plan.kpis()["lead_time_hours"], 2)
        self.assertEqual(plan.kpis()["dependency_compliance_pct"], 100.0)


if __name__ == "__main__":
    unittest.main()

