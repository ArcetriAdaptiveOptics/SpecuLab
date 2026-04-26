from specula.processing_objects.integrator import Integrator
from specula.base_processing_obj import InputDesc
from specula.data_objects.simul_params import SimulParams
from specula.base_value import BaseValue

from speculab.interactive_input import InteractiveInput, handle_interactive_inputs


class DynamicIntegrator(Integrator):
    """
    Dynamic integrator with runtime-adjustable gain and reset capability.

    This class extends :class:`Integrator` by allowing dynamic updates of the
    integration gain and providing a reset mechanism for internal filter states
    during runtime.

    Interactive Inputs
    ------------------
    int_gain : BaseValue, optional
        Dynamically update the integrator gain.
    reset : BaseValue, optional
        Trigger to reset the internal integrator state.
    """
    def __init__(self,
                 simul_params: SimulParams,
                 int_gain: float,
                 ff: list=None,
                 n_modes: int=None,
                 delay: float=0,
                 integration: bool=True,
                 target_device_idx: int=None,
                 precision: int=None
                ):
        """
        Parameters
        ----------
        simul_params : SimulParams
            Simulation parameters object.
        int_gain : float
            Initial integrator gain.
        ff : list, optional
            Feedforward coefficients for the IIR filter.
        n_modes : int, optional
            Number of modes for modal integration.
        delay : float, optional
            Delay applied to the integrator (in simulation time units).
            Default is 0.
        integration : bool, optional
            If True, enable integration behavior. Default is True.
        target_device_idx : int, optional
            Target device index for computation (e.g., CPU/GPU).
        precision : int, optional
            Numerical precision for internal data  (0 for double, 1 for single).
        """
        super().__init__(simul_params=simul_params,
                         int_gain=int_gain,
                         ff=ff,
                         n_modes=n_modes,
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
