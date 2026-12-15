class SimulationState:

    def __init__(self):
        self.reset()
        self.world_name = None
        self.vehicles = []
        self.running = False

    def get_state(self):

        return {
            "world_name": self.world_name,
            "vehicles": self.vehicles.copy(),
            "running": self.running
        }

    def create_world(self, world_name):
        self.world_name = world_name
        self.vehicles = []
        self.running = False

    def reset(self):
        self.world_name = None
        self.vehicles = []
        self.running = False