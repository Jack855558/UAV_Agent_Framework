
import asyncio
import math


class FlightController:

    def __init__(
        self,
        connection,
        command_timeout=15.0
    ):

        self.validate_positive_number(
            command_timeout,
            "Command timeout"
        )

        self.connection = connection
        self.command_timeout = command_timeout


    @staticmethod
    def validate_positive_number(value, name):

        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or value <= 0
        ):

            raise ValueError(
                f"{name} must be a positive finite number."
            )


    def require_connection(self):

        self.connection.require_connection()


    async def execute_command(self, command, *args):

        self.require_connection()

        return await asyncio.wait_for(
            command(*args),
            timeout=self.command_timeout
        )


    async def configure_takeoff(self, altitude_m=5.0):

        self.validate_positive_number(
            altitude_m,
            "Takeoff altitude"
        )

        if not 2.0 <= altitude_m <= 10.0:

            raise ValueError(
                "Simulation takeoff altitude must "
                "be between 2 and 10 metres."
            )

        self.require_connection()

        await self.execute_command(
            self.connection.system.action.set_takeoff_altitude,
            float(altitude_m)
        )

        return {
            "success": True,
            "action": "configure_takeoff",
            "altitude_m": float(altitude_m)
        }


    async def arm(self):

        self.require_connection()

        health = await self.connection.get_health()
        state = await self.connection.get_flight_state()

        if not all(health.values()):

            raise RuntimeError(
                "UAV health checks failed."
            )

        if state["armed"] or state["in_air"]:

            raise RuntimeError(
                "UAV must be disarmed and on the ground."
            )

        await self.execute_command(
            self.connection.system.action.arm
        )

        return {
            "success": True,
            "action": "arm",
            "message": "Arm command accepted."
        }


    async def takeoff(self):

        self.require_connection()

        state = await self.connection.get_flight_state()

        if not state["armed"]:

            raise RuntimeError(
                "UAV must be armed before takeoff."
            )

        if state["in_air"]:

            raise RuntimeError(
                "UAV is already airborne."
            )

        await self.execute_command(
            self.connection.system.action.takeoff
        )

        return {
            "success": True,
            "action": "takeoff",
            "message": "Takeoff command accepted."
        }


    async def land(self):

        self.require_connection()

        await self.execute_command(
            self.connection.system.action.land
        )

        return {
            "success": True,
            "action": "land",
            "message": "Landing command accepted."
        }
