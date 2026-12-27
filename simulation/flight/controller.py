import asyncio
import math
from mavsdk_grpc.offboard import PositionNedYaw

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


    async def start_position_control(self):

        self.require_connection()

        state = await self.connection.get_flight_state()

        if (
            state["armed"] is not True
            or state["in_air"] is not True
        ):

            raise RuntimeError(
                "Position control requires an airborne UAV."
            )

        local = await self.connection.get_local_position()

        position = local["position"]

        system = self.connection.system

        # Provide an initial setpoint before entering
        # offboard mode.

        await self.execute_command(
            system.offboard.set_position_ned,
            PositionNedYaw(
                position["north_m"],
                position["east_m"],
                position["down_m"],
                0.0
            )
        )

        await self.execute_command(
            system.offboard.start
        )

        return {
            "success": True,
            "action": "start_position_control",
            "initial_position": position
        }


    async def set_position_target(
        self,
        north_m,
        east_m,
        down_m,
        yaw_deg=0.0
    ):

        self.require_connection()

        values = {
            "north_m": north_m,
            "east_m": east_m,
            "down_m": down_m,
            "yaw_deg": yaw_deg
        }

        for name, value in values.items():

            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
            ):

                raise ValueError(
                    f"{name} must be a finite number."
                )

        system = self.connection.system

        active = await self.execute_command(
            system.offboard.is_active
        )

        if not active:

            raise RuntimeError(
                "Offboard position control is not active."
            )

        await self.execute_command(
            system.offboard.set_position_ned,
            PositionNedYaw(
                float(north_m),
                float(east_m),
                float(down_m),
                float(yaw_deg)
            )
        )

        return {
            "success": True,
            "action": "set_position_target",
            "target": values
        }


    async def stop_position_control(self):

        self.require_connection()

        system = self.connection.system

        active = await self.execute_command(
            system.offboard.is_active
        )

        if active:

            await self.execute_command(
                system.offboard.stop
            )

        return {
            "success": True,
            "action": "stop_position_control"
        }
