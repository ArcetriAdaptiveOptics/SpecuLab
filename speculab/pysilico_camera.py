
from specula.base_value import BaseValue
from specula.base_processing_obj import BaseProcessingObj
from specula.data_objects.pixels import Pixels
from specula.scalar_values import FloatValue
from specula.connections import InputValue

import pysilico


class PysilicoCamera(BaseProcessingObj):
    '''
    Interface to a Pysilico camera
    '''
    def __init__(self,
                 host: str=None,
                 port: int=None,
                 name: str=None,
                 roi_topleft_xy: tuple=None,
                 roi_bottomright_xy: tuple=None,
                 target_device_idx=None,
                 precision=None
                ):
        super().__init__(target_device_idx=target_device_idx, precision=precision)

        if (host is None or port is None) and (name is None):
            raise ValueError('Either host and port are set, or name must be set')

        if name is not None:
            self.camera = pysilico.get(name)
        else:
            self.camera = pysilico.camera(host, port)
        self.inputs['in_trigger'] = InputValue(type=BaseValue, optional=True)
        self.inputs['in_exposure_time_ms'] = InputValue(type=FloatValue, optional=True)

        self.triggered = False
        self.roi = roi_topleft_xy, roi_bottomright_xy

        # Get one frame to setup the output size
        frame = self.camera.getFutureFrames(1).toNumpyArray()
        frame = self.apply_roi(frame)
        self.outputs['out_pixels'] = Pixels(frame.shape[1], frame.shape[0], target_device_idx=target_device_idx)
    
    def apply_roi(self, frame):
        if self.roi != (None, None):
            frame = frame[self.roi[0][1]:self.roi[1][1], self.roi[0][0]:self.roi[1][0]]
        return frame

    def prepare_trigger(self, t):
        super().prepare_trigger(t)
        trigger = self.local_inputs['in_trigger']
        self.triggered = (trigger is not None and trigger.generation_time == self.current_time) or \
                          trigger is None

        try:
            exposure_time_input = self.local_inputs['in_exposure_time_ms']
            if exposure_time_input is not None and exposure_time_input.generation_time == self.current_time:
                exptime_ms = float(exposure_time_input.value)
                print(f'Setting exposure time to {exptime_ms} ms')
                self.camera.setExposureTime(exptime_ms)
        except Exception as e:
            print(f'Exception: {e}')

    def trigger_code(self):
        if self.triggered:
            frame = self.camera.getFutureFrames(1).toNumpyArray()
            self.outputs['out_pixels'].pixels[:] = self.apply_roi(frame)

    def post_trigger(self):
        super().post_trigger()
        if self.triggered:
            self.outputs['out_pixels'].generation_time = self.current_time
