from __future__ import annotations

import random

from cnciq_simulator.model import MachineSimulator


def baseline_rows(count: int) -> list[dict[str, float]]:
    simulator = MachineSimulator()
    rows = []
    for tick in range(count):
        frame = simulator.sample(tick)
        rows.append(
            {
                "spindle_load_pct": frame.spindle_load_pct + random.gauss(0, 1.5),
                "vibration_mm_s": frame.vibration_mm_s + random.gauss(0, 0.08),
                "spindle_rpm": frame.spindle_rpm + random.gauss(0, 20),
                "coolant_temp_c": frame.coolant_temp_c + random.gauss(0, 0.3),
            }
        )
    return rows
