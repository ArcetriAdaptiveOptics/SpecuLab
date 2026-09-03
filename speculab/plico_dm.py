from specula.base_processing_obj import BaseProcessingObj
from specula.base_value import BaseValue
from specula.data_objects.electric_field import ElectricField
from specula.data_objects.ifunc import IFunc
from specula.data_objects.ifunc_inv import IFuncInv
from specula.connections import InputValue
from specula import cpuArray

import plico_dm


class PlicoDM(BaseProcessingObj):
    '''Interface to Plico DM

    If the "in_commands" input is used, commands are sent directly to plico.
    Otherwise, the "in_ef" wavefront input is multiplied by the inverse ifunc
    to obtain the commands.
    The inverse ifunc can be passed directly, or if an ifunc is provided,
    it will be inverted during setup().
    '''
    def __init__(self,
                 host: str=None,
                 port: int=None,
                 name: str=None,
                 m2c= None,
                 flat_cmd=None,
                 zero_at_setup: bool=False,
                 ifunc: IFunc=None,
                 ifunc_inv: IFuncInv=None,
                 target_device_idx=None,
                 precision=None
                ):
        super().__init__(target_device_idx=target_device_idx, precision=precision)

        if (host is None or port is None) and (name is None):
            raise ValueError('Either host and port are set, or name must be set')

        if name is not None:
            self.dm = plico_dm.get(name)
        else:
            self.dm = plico_dm.deformableMirror(host, port)

        self.m2c = m2c
        self.flat_cmd = flat_cmd
        self.zero_at_setup = zero_at_setup
        self.ifunc = ifunc
        self.ifunc_inv = ifunc_inv
        self.inputs['in_commands'] = InputValue(type=BaseValue, optional=True)
        self.inputs['in_ef'] = InputValue(type=ElectricField, optional=True)
        self.outputs['out_trigger'] = BaseValue(target_device_idx=target_device_idx)

    def trigger_code(self):
        in_commands = self.local_inputs['in_commands']
        if in_commands:
            commands = in_commands.value
            if self.m2c is not None:
                commands = self.m2c @ commands
            if self.flat_cmd is not None:
                commands = self.flat_cmd + commands
            self.dm.set_shape(cpuArray(commands))
        else:
            ef = self.local_inputs['in_ef']
            wf = self.to_xp(ef.phaseInNm[self.ifunc_inv.idx_inf_func]).ravel()
            commands = wf @ self.ifunc_inv.ifunc_inv
            self.dm.set_shape(cpuArray(commands))

    def post_trigger(self):
        self.outputs['out_trigger'].value = 1
        self.outputs['out_trigger'].generation_time = self.current_time

    def setup(self):
        if self.m2c is not None:
            matrix = getattr(self.m2c, 'm2c', self.m2c)
            self.m2c = self.to_xp(matrix).astype(self.dtype, copy=False)

        if self.flat_cmd is not None:
            self.flat_cmd = self.to_xp(self.flat_cmd).astype(self.dtype, copy=False).ravel()
            self.dm.set_shape(cpuArray(self.flat_cmd))
        elif self.zero_at_setup:
            n_acts = self.m2c.shape[0] if self.m2c is not None else 820
            self.dm.set_shape(cpuArray(self.xp.zeros(n_acts, dtype=self.dtype)))

        cmd = self.inputs['in_commands'].get(self.target_device_idx)
        ef = self.inputs['in_ef'].get(self.target_device_idx)
        if cmd and ef:
            raise ValueError('Only one of the two inputs "in_commands" and "in_ef" can be connected')

        if ef:
            if self.ifunc is None and self.ifunc_inv is None:
                raise ValueError('One of "ifunc" and "ifunc_inv" parameters is mandatory when the EF input is connected')
            if self.ifunc_inv is None:
                self.ifunc_inv = self.ifunc.inverse()
