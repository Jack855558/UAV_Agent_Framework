from simulation.defenses.base import CommunicationDefense
from simulation.defenses.no_defense import NoDefense
from simulation.defenses.predictive import PredictiveDefense


class DefenseRegistry:

    def __init__(self):

        self.defenses = {}

        self.register(NoDefense)
        self.register(PredictiveDefense)

    def register(self, defense_class):

        if (
            not isinstance(defense_class, type)
            or not issubclass(
                defense_class,
                CommunicationDefense
            )
        ):

            raise ValueError(
                "Defense must implement CommunicationDefense."
            )

        name = defense_class.name

        if not isinstance(name, str) or not name:

            raise ValueError(
                "Defense must have a valid name."
            )

        if name in self.defenses:

            raise ValueError(
                f"Defense already registered: {name}"
            )

        self.defenses[name] = defense_class

    def create(self, configuration=None):

        if configuration is None:

            configuration = {
                "name": "none"
            }

        if not isinstance(configuration, dict):

            raise ValueError(
                "Defense configuration must be a dictionary."
            )

        configuration = configuration.copy()

        name = configuration.pop(
            "name",
            None
        )

        if (
            not isinstance(name, str)
            or name not in self.defenses
        ):

            raise ValueError(
                f"Unsupported defense: {name}"
            )

        defense_class = self.defenses[name]

        try:

            return defense_class(
                **configuration
            )

        except TypeError as error:

            raise ValueError(
                f"Invalid configuration for defense: {name}"
            ) from error

    def list_defenses(self):

        return sorted(
            self.defenses.keys()
        )

    def describe(self):

        return {
            name: {
                "name": name,
                "default_configuration": (
                    defense_class().get_configuration()
                )
            }
            for name, defense_class
            in self.defenses.items()
        }
