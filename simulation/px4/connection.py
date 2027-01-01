
import asyncio
import math
import time

from mavsdk_grpc import System


class PX4Connection:

    def __init__(
        self,
        instance_id=0,
        connection_timeout=30.0,
        telemetry_timeout=15.0,
        system_factory=None
    ):

        if (
            type(instance_id) is not int
            or not 0 <= instance_id <= 2
        ):

            raise ValueError(
                "Instance ID must be between 0 and 2."
            )

        self.validate_timeout(connection_timeout)
        self.validate_timeout(telemetry_timeout)

        self.instance_id = instance_id

        self.vehicle_name = f"x500_{instance_id}"

        self.udp_port = 14540 + instance_id
        self.grpc_port = 50051 + instance_id

        self.system_address = (
            f"udpin://127.0.0.1:{self.udp_port}"
        )

        self.connection_timeout = connection_timeout
        self.telemetry_timeout = telemetry_timeout

        self.system_factory = (
            system_factory
            if system_factory is not None
            else System
        )

        self.system = None
        self.connected = False


    @staticmethod
    def validate_timeout(timeout):

        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or not math.isfinite(timeout)
            or timeout <= 0
        ):

            raise ValueError(
                "Timeout must be a positive finite number."
            )


    async def wait_for_connection(self):

        async for state in self.system.core.connection_state():

            if state.is_connected:

                return True

        raise ConnectionError(
            "Connection state stream ended."
        )


    async def connect(self):

        if self.system is not None:

            raise RuntimeError(
                "Close the existing connection first."
            )

        self.system = self.system_factory(
            port=self.grpc_port
        )

        try:

            await asyncio.wait_for(
                self.system.connect(
                    system_address=self.system_address
                ),
                timeout=self.connection_timeout
            )

            await asyncio.wait_for(
                self.wait_for_connection(),
                timeout=self.connection_timeout
            )

            self.connected = True

            return {
                "success": True,
                "vehicle_name": self.vehicle_name,
                "instance_id": self.instance_id,
                "udp_port": self.udp_port,
                "grpc_port": self.grpc_port,
                "message": "PX4 connection established."
            }

        except BaseException:

            await self.close()

            raise

    async def connect_with_retry(
        self,
        attempts=3,
        retry_delay=2.0
    ):

        if type(attempts) is not int or attempts < 1:

            raise ValueError(
                "Attempts must be a positive integer."
            )

        if (
            isinstance(retry_delay, bool)
            or not isinstance(retry_delay, (int, float))
            or not math.isfinite(retry_delay)
            or retry_delay < 0
        ):

            raise ValueError("Invalid retry delay.")

        if self.system is not None or self.connected:

            raise RuntimeError(
                "Close the existing connection first."
            )

        connection_errors = []

        for attempt in range(1, attempts + 1):

            try:

                result = await self.connect()

                return {
                    **result,
                    "connection_attempts": attempt,
                    "connection_errors": connection_errors,
                    "recovered": attempt > 1
                }

            except Exception as error:

                recoverable = (
                    isinstance(
                        error,
                        (TimeoutError, ConnectionError)
                    )
                    or type(error).__name__
                    == "MavsdkServerExitedError"
                )

                connection_errors.append({
                    "attempt": attempt,
                    "error_type": type(error).__name__,
                    "error": str(error),
                    "recoverable": recoverable
                })

                if self.system is not None or self.connected:

                    return {
                        "success": False,
                        "vehicle_name": self.vehicle_name,
                        "connection_attempts": attempt,
                        "connection_errors": connection_errors,
                        "recovered": False,
                        "message": "Connection cleanup incomplete."
                    }

                if not recoverable or attempt == attempts:

                    return {
                        "success": False,
                        "vehicle_name": self.vehicle_name,
                        "connection_attempts": attempt,
                        "connection_errors": connection_errors,
                        "recovered": False,
                        "message": str(error)
                    }

                await asyncio.sleep(retry_delay)

    def require_connection(self):

        if self.system is None or not self.connected:

            raise RuntimeError(
                "PX4 connection is not established."
            )


    async def read_telemetry(self, stream_factory):

        self.require_connection()

        stream = stream_factory()

        try:

            return await asyncio.wait_for(
                anext(stream),
                timeout=self.telemetry_timeout
            )

        finally:

            await stream.aclose()


    async def get_health(self):

        self.require_connection()

        health = await self.read_telemetry(
            self.system.telemetry.health
        )

        return {
            "local_position_ok": (
                health.is_local_position_ok
            ),
            "global_position_ok": (
                health.is_global_position_ok
            ),
            "home_position_ok": (
                health.is_home_position_ok
            ),
            "armable": health.is_armable
        }


    async def get_global_position(self):

        self.require_connection()

        position = await self.read_telemetry(
            self.system.telemetry.position
        )

        return {
            "latitude_deg": position.latitude_deg,
            "longitude_deg": position.longitude_deg,
            "absolute_altitude_m": (
                position.absolute_altitude_m
            ),
            "relative_altitude_m": (
                position.relative_altitude_m
            )
        }


    async def get_local_position(self):

        self.require_connection()

        sample = await self.read_telemetry(
            self.system.telemetry.position_velocity_ned
        )

        return {
            "position": {
                "north_m": sample.position.north_m,
                "east_m": sample.position.east_m,
                "down_m": sample.position.down_m
            },
            "velocity": {
                "north_m_s": sample.velocity.north_m_s,
                "east_m_s": sample.velocity.east_m_s,
                "down_m_s": sample.velocity.down_m_s
            }
        }


    async def get_flight_state(self):

        self.require_connection()

        armed, in_air, flight_mode = await asyncio.gather(
            self.read_telemetry(
                self.system.telemetry.armed
            ),
            self.read_telemetry(
                self.system.telemetry.in_air
            ),
            self.read_telemetry(
                self.system.telemetry.flight_mode
            )
        )

        return {
            "armed": armed,
            "in_air": in_air,
            "flight_mode": str(flight_mode)
        }


    async def get_snapshot(self):

        self.require_connection()

        start_time = time.monotonic()

        health, global_position, local, flight_state = (
            await asyncio.gather(
                self.get_health(),
                self.get_global_position(),
                self.get_local_position(),
                self.get_flight_state()
            )
        )

        return {
            "vehicle_name": self.vehicle_name,
            "instance_id": self.instance_id,
            "timestamp": time.time(),
            "collection_seconds": (
                time.monotonic() - start_time
            ),
            "health": health,
            "global_position": global_position,
            "local_position": local["position"],
            "velocity": local["velocity"],
            "flight_state": flight_state
        }


    async def wait_until_ready(self, timeout=60.0):

        self.require_connection()
        self.validate_timeout(timeout)

        deadline = time.monotonic() + timeout

        while True:

            remaining = deadline - time.monotonic()

            if remaining <= 0:

                raise TimeoutError(
                    f"{self.vehicle_name} is not ready."
                )

            health = await asyncio.wait_for(
                self.get_health(),
                timeout=remaining
            )

            if all(health.values()):

                return health

            await asyncio.sleep(
                min(
                    1.0,
                    max(0, deadline - time.monotonic())
                )
            )


    async def close(self):

        system = self.system

        self.connected = False

        if system is None:

            return

        # MAVSDK v3 manages its bundled server internally.
        # This private cleanup method is version-dependent.

        stop_server = getattr(
            system,
            "_stop_mavsdk_server",
            None
        )

        if callable(stop_server):

            stop_server()

        self.system = None


    async def __aenter__(self):

        await self.connect()

        return self


    async def __aexit__(
        self,
        exc_type,
        exc_value,
        traceback
    ):

        await self.close()
