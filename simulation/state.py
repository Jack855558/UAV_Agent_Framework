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

    def set_vehicles(self, vehicles):

        if not isinstance(vehicles, list):

            raise ValueError(
                "Vehicles must be a list."
            )

        if any(
            not isinstance(vehicle, str)
            or not vehicle.strip()
            for vehicle in vehicles
        ):

            raise ValueError(
                "Vehicle names must be non-empty strings."
            )

        if len(vehicles) != len(set(vehicles)):

            raise ValueError(
                "Vehicle names must be unique."
            )

        if self.world_name is None:

            raise ValueError(
                "Cannot set vehicles without a world."
            )

        self.vehicles = vehicles.copy()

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
