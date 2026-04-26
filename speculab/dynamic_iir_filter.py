from specula.processing_objects.iir_filter import IirFilter
from specula.base_processing_obj import InputDesc
from specula.data_objects.iir_filter_data import IirFilterData
from specula.data_objects.simul_params import SimulParams
from specula.base_value import BaseValue
from specula import cpuArray

from speculab.interactive_input import InteractiveInput, handle_interactive_inputs


class DynamicIirFilter(IirFilter):
    """ 
    Dynamic Infinite Impulse Response filter processing object.
    Same as standard IIR filter, with dynamic parameters.
    
    Parameters
    ----------
    simul_params : SimulParams
        Simulation parameters containing time step information
    iir_filter_data : IirFilterData
        Filter coefficients (numerator and denominator)
    delay : float, optional
        Delay in frames to apply to the output (default: 0)
    integration : bool, optional
        If False, disables feedback terms (converts IIR to FIR).
        This is done by masking the denominator coefficients while
        preserving the normalizing factor. (default: True)
    target_device_idx : int, optional
        Target device for computation (-1 for CPU, >=0 for GPU)
    precision : int, optional
        Numerical precision (0 for double, 1 for single)
    
    Notes
    -----
    When integration=False, the filter becomes purely feedforward (FIR),
    removing all feedback/memory from previous outputs while maintaining
    the gain characteristics defined by the numerator coefficients.
    """

    def __init__(self,
                 simul_params: SimulParams,
                 iir_filter_data: IirFilterData,
                 delay: float = 0,
                 integration: bool = True,
                 target_device_idx=None,
                 precision=None):

        super().__init__(
            simul_params=simul_params,
            iir_filter_data=iir_filter_data,
            delay=delay,
            integration=integration,
            target_device_idx=target_device_idx,
            precision=precision)

        self.inputs['reset'] = InteractiveInput(type=BaseValue, handler=self.handle_reset)
        self.inputs['int_gain'] = InteractiveInput(type=BaseValue, handler=self.handle_gain)

    @classmethod
    def input_names(cls):
        return super().input_names().update(
            {'reset': InputDesc(BaseValue, 'Trigger to reset internal filter state (optional)'),
            'int_gain': InputDesc(BaseValue, 'Dynamic integrator gain update (optional)')}
        )

     def prepare_trigger(self, t):
        super().prepare_trigger(t)
        handle_interactive_inputs(self)

    def handle_gain(self, value):
        int_gain = cpuArray(value)
        self.iir_filter_data.set_gain(int_gain)

    def handle_reset(self, value):
        self.reset_states()