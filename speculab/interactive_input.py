

from specula.connections import InputValue


def handle_interactive_inputs(obj):
    for name, input in obj.inputs.items():
        if isinstance(input, InteractiveInput):
            local_input = obj.local_inputs[name]
            if local_input is not None and local_input.generation_time == obj.current_time:
                try:
                    input.handler(local_input.get_value())
                except Exception as e:
                    print(f'Exception: {e.__class__.__name__}: {e}')


class InteractiveInput(InputValue):
    '''
    An InputValue used for interactive input
    '''
    def __init__(self, type, optional=True, handler=None):
        super().__init__(type, optional)
        self.handler = handler


