import unittest

from cnciq_simulator.model import MachineSimulator, Scenario
from cnciq_simulator import register_map as reg


class MachineSimulatorTests(unittest.TestCase):
    def setUp(self):
        self.simulator = MachineSimulator()

    def test_samples_are_deterministic(self):
        self.assertEqual(self.simulator.sample(7), self.simulator.sample(7))

    def test_cycle_phases_repeat_and_production_counter_increments(self):
        for tick in range(30):
            first = self.simulator.sample(tick)
            second = self.simulator.sample(tick + 30)
            self.assertEqual(first.phase, second.phase)
            self.assertEqual(first.holding_registers()[:6], second.holding_registers()[:6])
            self.assertEqual(first.holding_registers()[7:11], second.holding_registers()[7:11])
            self.assertLess(second.tool_life_min, first.tool_life_min)
            self.assertEqual(second.production_counter, first.production_counter + 1)

    def test_cut_cycle_generates_realistic_cnc_values_and_full_register_map(self):
        frame = self.simulator.sample(7)
        registers = frame.holding_registers()
        self.assertEqual(len(registers), reg.REGISTER_COUNT)
        self.assertEqual(registers[reg.MACHINE_STATUS], reg.MACHINE_RUNNING)
        self.assertGreater(registers[reg.SPINDLE_RPM], 1000)
        self.assertGreater(registers[reg.SPINDLE_LOAD], 500)
        self.assertGreater(registers[reg.VIBRATION], 50)
        self.assertGreater(registers[reg.FEED_RATE], 0)
        self.assertTrue(registers[reg.SENSOR_STATUS] & reg.STATUS_SIMULATED)

    def test_sensor_fault_and_estop_are_explicit_flags(self):
        fault = self.simulator.sample(1, Scenario.SENSOR_FAULT)
        estop = self.simulator.sample(1, Scenario.ESTOP)
        self.assertFalse(fault.data_valid)
        self.assertTrue(fault.holding_registers()[reg.SENSOR_STATUS] & reg.STATUS_SENSOR_FAULT)
        self.assertTrue(estop.holding_registers()[reg.SENSOR_STATUS] & reg.STATUS_ESTOP)
        self.assertEqual(estop.machine_status, reg.MACHINE_ALARM)

    def test_anomaly_scenarios_exceed_thresholds(self):
        self.assertGreater(self.simulator.sample(5, Scenario.HIGH_VIBRATION).vibration_mm_s, 4.5)
        self.assertGreater(self.simulator.sample(5, Scenario.HIGH_LOAD).spindle_load_pct, 90)

    def test_negative_tick_is_rejected(self):
        with self.assertRaises(ValueError):
            self.simulator.sample(-1)


if __name__ == "__main__":
    unittest.main()
