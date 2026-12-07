import pytest

from cnciq_api.modbus import sample_from_registers


def test_parse_cnc_iq_v2_registers_and_scaled_units():
    registers = [2400, 520, 1350, 780, 2100, 625, 410, 12, 2, 5, 125, 238, 24, 1, 0, 1]
    sample = sample_from_registers(registers, machine_id=1, sequence=8)
    assert sample.spindle_rpm == 2400
    assert sample.feed_rate == 520
    assert sample.x_position_mm == 135
    assert sample.y_position_mm == 78
    assert sample.z_position_mm == 210
    assert sample.spindle_load_pct == 62.5
    assert sample.vibration_mm_s == 1.25
    assert sample.coolant_temp_c == 23.8
    assert sample.production_counter == 24
    assert sample.source == "openplc"
    assert sample.raw_registers == registers


def test_parse_marks_sensor_quality_and_rejects_short_map():
    registers = [2400, 520, 1350, 780, 2100, 625, 410, 12, 2, 2, 125, 238, 24, 0, 1003, 2]
    assert sample_from_registers(registers, 1, 1).quality == "sensor_fault"
    with pytest.raises(ValueError):
        sample_from_registers(registers[:12], 1, 1)


def test_simulated_provenance_bit_is_not_reported_as_real_plc_source():
    registers = [2400, 520, 1350, 780, 2100, 625, 410, 12, 2, 21, 125, 238, 24, 1, 0, 1]
    assert sample_from_registers(registers, 1, 2).source == "simulation"
