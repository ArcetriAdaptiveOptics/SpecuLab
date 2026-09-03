import time

import numpy as np

from specula.base_value import BaseValue
from specula.base_processing_obj import BaseProcessingObj
from specula.data_objects.pixels import Pixels
from specula.scalar_values import FloatValue
from specula.connections import InputValue

import pysilico
from pysilico.types.camera_frame import CameraFrame

FPS_SETTLE_S = 0.5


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
                 roi_offset_x: int = None,
                 roi_offset_y: int = None,
                 roi_cols: int = None,
                 roi_rows: int = None,
                 exposure_time_ms: float = None,
                 gain_db: float = None,
                 fps: float = None,
                 clear_camera_dark: bool = False,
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
        self.roi_offset_x = roi_offset_x
        self.roi_offset_y = roi_offset_y
        self.roi_cols = roi_cols
        self.roi_rows = roi_rows
        self.exposure_time_ms = exposure_time_ms
        self.gain_db = gain_db
        self.fps = fps
        self.clear_camera_dark = clear_camera_dark

        # Get one frame to setup the output size
        frame = self.camera.getFutureFrames(1).toNumpyArray()
        frame = self.apply_roi(frame)
        self.outputs['out_pixels'] = Pixels(frame.shape[1], frame.shape[0], target_device_idx=target_device_idx)

    def _apply_hardware_roi(self):
        if self.roi_cols is None or self.roi_rows is None:
            return
        ox = max(0, int(self.roi_offset_x or 0))
        oy = max(0, int(self.roi_offset_y or 0))
        w = max(1, int(self.roi_cols))
        h = max(1, int(self.roi_rows))
        self.camera.setParameter('offset_x', 0)
        self.camera.setParameter('offset_y', 0)
        self.camera.setParameter('cols', w)
        self.camera.setParameter('rows', h)
        self.camera.setParameter('offset_x', ox)
        self.camera.setParameter('offset_y', oy)
        self.logger.info(f'Set hardware ROI offset=({ox},{oy}) size={w}x{h}')

    def _apply_camera_timing(
        self,
        fps=None,
        gain_db=None,
        exposure_time_ms=None,
    ):
        """Apply fps -> gain -> exposure (order matters for readout / TT sync)."""
        if fps is not None:
            self.logger.info(f'Setting camera fps to {fps} Hz')
            self.camera.setParameter('fps', float(fps))
            time.sleep(FPS_SETTLE_S)
        if gain_db is not None:
            self.logger.info(f'Setting camera gain to {gain_db} dB')
            self.camera.setParameter('gain', float(gain_db))
        if exposure_time_ms is not None:
            self.logger.info(f'Setting camera exposure to {exposure_time_ms} ms')
            self.camera.setExposureTime(float(exposure_time_ms))

    def setup(self):
        super().setup()
        self._apply_hardware_roi()
        self._apply_camera_timing(
            fps=self.fps,
            gain_db=self.gain_db,
            exposure_time_ms=self.exposure_time_ms,
        )
        if self.roi_cols is not None and self.roi_rows is not None:
            frame = self.camera.getFutureFrames(1).toNumpyArray()
            frame = self.apply_roi(frame)
            h, w = frame.shape
            if (
                self.outputs['out_pixels'].pixels.shape[0] != h
                or self.outputs['out_pixels'].pixels.shape[1] != w
            ):
                self.outputs['out_pixels'] = Pixels(
                    w, h, target_device_idx=self.target_device_idx,
                )
        if self.clear_camera_dark:
            frame = self.camera.getFutureFrames(1).toNumpyArray()
            dark_u16 = np.zeros(frame.shape, dtype=np.uint16)
            self.camera.setDarkFrame(CameraFrame(dark_u16))
            self.logger.info(
                'Cleared pysilico camera dark (SPECULA uses FITS dark only)'
            )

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
                self.exposure_time_ms = exptime_ms
                print(f'Setting exposure time to {exptime_ms} ms')
                self._apply_camera_timing(
                    fps=self.fps,
                    gain_db=self.gain_db,
                    exposure_time_ms=exptime_ms,
                )
        except Exception as e:
            print(f'Exception: {e}')

    def trigger_code(self):
        if self.triggered:
            frame = self.camera.getFutureFrames(1).toNumpyArray()
            frame = self.to_xp(self.apply_roi(frame), dtype=self.dtype)
            self.outputs['out_pixels'].pixels[:] = frame

    def post_trigger(self):
        super().post_trigger()
        if self.triggered:
            self.outputs['out_pixels'].generation_time = self.current_time
