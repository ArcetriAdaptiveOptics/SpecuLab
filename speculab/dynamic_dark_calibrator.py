import os
from specula.base_processing_obj import BaseProcessingObj, InputDesc, OutputDesc
from specula.base_value import BaseValue
from specula.data_objects.pixels import Pixels
from specula.connections import InputValue
from specula.lib import utils


from speculab.interactive_input import InteractiveInput, handle_interactive_inputs


class DynamicDarkCalibrator(BaseProcessingObj):
    """
    Dynamic dark frame calibrator for pixel streams.

    This processing object computes and applies a dark frame correction
    by averaging a configurable number of input frames. The resulting
    dark frame is subtracted from incoming pixel data in all subsequent
    loop iterations.

    The calibration process is controlled via input triggers and can
    be dynamically reset, updated, saved, or loaded during runtime.

    Inputs
    ------
    in_pixels : Pixels
        Input pixel frame to be processed.

    Interactive inputs
    ------------------
    in_trigger : BaseValue, optional
        Trigger signal to start dark frame acquisition. When received,
        the object begins integrating `nframes` frames.
    in_nframes : BaseValue, optional
        Dynamically updates the number of frames used for calibration.
    in_load : BaseValue, optional
        Filename of a dark frame to load from disk (FITS format).
    in_save : BaseValue, optional
        Filename used to save the current dark frame to disk.
    in_reset : BaseValue, optional
        Resets the current dark frame to zero.

    Outputs
    -------
    out_darkframe : Pixels
        The current dark frame computed by averaging input frames.
    out_subtracted_pixels : Pixels
        Input pixels with the dark frame subtracted.

    Behavior
    --------
    - On trigger, accumulates `nframes` input frames and computes their mean
      to update the dark frame.
    - Continuously outputs dark-subtracted pixel data.
    - Supports runtime interaction for resetting, saving, loading, and
      modifying calibration parameters.

    .. note::
        The dark frame is only updated after all ``nframes`` have been collected.

    .. note::
        Output pixel dimensions and properties are initialized during :meth:`setup`.

    .. note::
        Dark frames are stored in FITS format.

    .. seealso::
        :class:`~specula.base_processing_obj.BaseProcessingObj`,
        :class:`~specula.data_objects.pixels.Pixels`

    """
    def __init__(self,
                 data_dir: str,      # Set by main Simul object
                 nframes: int,
                 overwrite: bool = False,
                 target_device_idx: int = None,
                 precision: int = None):
        """
        Parameters
        ----------
        data_dir : str
            Directory where dark frames are saved to and loaded from.
            Usually set automatically by CalibManager.
        nframes : int
            Number of frames to integrate when computing the dark frame.
            Must be greater than zero.
        overwrite : bool, optional
            If True, overwrite existing files when saving dark frames.
            Default is False.
        target_device_idx : int, optional
            Target device index for computation (e.g., CPU/GPU selection).
        precision : int, optional
            Numerical precision for internal data.
        """
        super().__init__(target_device_idx=target_device_idx, precision=precision)

        if nframes <= 0:
            raise ValueError(f'Number of frames is {nframes} and must be greater than zero')

        self.nframes = nframes
        self.data_dir = data_dir
        self.overwrite = overwrite
        self.integrated_pixels = None
        self.counter = 0

        # Inputs
        self.inputs['in_pixels'] = InputValue(type=Pixels)
        self.inputs['in_trigger'] = InteractiveInput(type=BaseValue, handler=self.handle_trigger)
        self.inputs['in_nframes'] = InteractiveInput(type=BaseValue, handler=self.handle_nframes)
        self.inputs['in_load'] = InteractiveInput(type=BaseValue, handler=self.handle_load)
        self.inputs['in_save'] = InteractiveInput(type=BaseValue, handler=self.handle_save)
        self.inputs['in_reset'] = InteractiveInput(type=BaseValue, handler=self.handle_reset)

        # Outputs
        self.darkframe = Pixels(
            dimx=0, dimy=0,  # Will be set after first trigger
            target_device_idx=self.target_device_idx,
            precision=self.precision
        )
        self.subtracted_pixels = Pixels(
            dimx=0, dimy=0,  # Will be set after first trigger
            target_device_idx=self.target_device_idx,
            precision=self.precision
        )
        self.outputs['out_darkframe'] = self.darkframe
        self.outputs['out_subtracted_pixels'] = self.subtracted_pixels

    @classmethod
    def input_names(cls):
        return {'in_pixels': InputDesc(Pixels, 'Input pixel frame to be dark-subtracted'),
                'in_trigger': InputDesc(BaseValue, 'Trigger signal to start dark frame acquisition (optional)'),
                'in_nframes': InputDesc(BaseValue, 'Dynamically updates the number of integration frames (optional)'),
                'in_load': InputDesc(BaseValue, 'Filename of a dark frame to load from disk (optional)'),
                'in_save': InputDesc(BaseValue, 'Filename to save the current dark frame to disk (optional)'),
                'in_reset': InputDesc(BaseValue, 'Resets the current dark frame to zero (optional)')}

    @classmethod
    def output_names(cls):
        return {'out_darkframe': OutputDesc(Pixels, 'Current dark frame computed by averaging input frames'),
                'out_subtracted_pixels': OutputDesc(Pixels, 'Input pixels with the dark frame subtracted')}

    def setup(self):
        """Resize output darkframe to match input pixel dimensions and properties"""
        super().setup()

        in_pixels = self.local_inputs['in_pixels']

        dimy, dimx = in_pixels.size
        self.darkframe.resize(dimx,
                              dimy,
                              in_pixels.bpp,
                              in_pixels.signed)
        self.subtracted_pixels.resize(dimx,
                                      dimy,
                                      in_pixels.bpp,
                                      in_pixels.signed)
        self.integrated_pixels = self.darkframe.pixels * 0

    def prepare_trigger(self, t):
        super().prepare_trigger(t)
        handle_interactive_inputs(self)

    def trigger_code(self):
        """Main calibration function"""
        
        value = self.local_inputs['in_pixels'].pixels

        self.subtracted_pixels.pixels = value - self.darkframe.pixels
        self.subtracted_pixels.generation_time = self.current_time

        if self.counter == 0:
            return

        self.integrated_pixels += value
        self.counter -= 1

        if self.counter == 0:
            self.darkframe.pixels[:] = (self.integrated_pixels / self.nframes).astype(self.darkframe.pixels.dtype)
            self.darkframe.generation_time = self.current_time
            self.integrated_pixels *= 0

    def handle_trigger(self, value):
        self.counter = self.nframes

    def handle_reset(self, value):
        self.darkframe.pixels *= 0

    def handle_nframes(self, value):
        nframes = int(value)
        if nframes <= 0:
            raise ValueError(f'Number of frames is {nframes} and must be greater than zero')
        self.nframes = nframes

    def handle_load(self, value):
        filename = str(value)
        if not filename.endswith('.fits'):
            filename += '.fits'
        fullpath = os.path.join(self.data_dir, filename)
        self.darkframe.restore(fullpath)
        self.darkframe.generation_time = self.current_time

    def handle_save(self, value):
        """Save dark frame data to disk as a FITS file"""

        filename = value
        if not filename:
            filename = utils.make_tn()

        if not filename.endswith('.fits'):
            filename += '.fits'
        file_path = os.path.join(self.data_dir, filename)

        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        self.darkframe.save(file_path, overwrite=self.overwrite)

        self.logger.info(f'Saved dark frame data: {file_path}')


