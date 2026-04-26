import specula
specula.init(0)

import unittest
from specula.base_value import BaseValue
from speculab.dynamic_pyr_pupdata_calibrator import DynamicPyrPupdataCalibrator
from speculab_testlib import cpu_and_gpu


class TestDynamicPyrPupdataCalibrator(unittest.TestCase):

    @cpu_and_gpu
    def test_interactive_inputs(self, target_device_idx, xp):
        """Test that interactive inputs are processed"""

        calibrator = DynamicPyrPupdataCalibrator(
            data_dir="/tmp",
            auto_detect_obstruction=True,
            target_device_idx=target_device_idx
        )

        # Float input
        thr1 = BaseValue(value=3.1415)
        thr1.generation_time = 42
        calibrator.inputs['in_thr1'].set(thr1)
        calibrator.check_ready(42)
        assert calibrator.thr1 == 3.1415

        # String input converted to float
        thr1 = BaseValue(value='0.123')
        thr1.generation_time = 42
        calibrator.inputs['in_thr1'].set(thr1)
        calibrator.check_ready(42)

        assert calibrator.thr1 == 0.123

        # Float input
        thr2 = BaseValue(value=3.1415)
        thr2.generation_time = 42
        calibrator.inputs['in_thr2'].set(thr2)
        calibrator.check_ready(42)
        assert calibrator.thr2 == 3.1415

        # String input converted to float
        thr2 = BaseValue(value='0.123')
        thr2.generation_time = 42
        calibrator.inputs['in_thr2'].set(thr2)
        calibrator.check_ready(42)

        assert calibrator.thr2 == 0.123

        
