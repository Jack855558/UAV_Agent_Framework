class SimulationState:

    def __init__(self):
        self.reset()
        self.world_name = None
        self.vehicles = []
        self.running = False

    def reset(self):
        self.world_name = None
        self.vehicles = []
        self.running = False

    def create_world(self, world_name):
        self.world_name = world_name
        self.vehicles = []
        self.running = False

    def mark_running(self):

        if self.world_name is None:

            raise ValueError(
                "Cannot mark simulation as running "
                "without a world."
            )

        self.running = True

    def mark_stopped(self):

        self.running = False

    def get_state(self):
        return {
            "world_name": self.world_name,
            "vehicles": self.vehicles.copy(),
            "running": self.running
        }
