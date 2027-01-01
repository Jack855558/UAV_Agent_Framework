
import asyncio
import time


class SwarmController:

    def __init__(self, connections):

        if not isinstance(
            connections,
            (list, tuple)
        ):

            raise ValueError(
                "Connections must be a list or tuple."
            )

        if not 2 <= len(connections) <= 3:

            raise ValueError(
                "Swarm must contain two or three UAVs."
            )

        instance_ids = [
            connection.instance_id
            for connection in connections
        ]

        if len(set(instance_ids)) != len(instance_ids):

            raise ValueError(
                "Duplicate PX4 instance IDs."
            )

        vehicle_names = [
            connection.vehicle_name
            for connection in connections
        ]

        if len(set(vehicle_names)) != len(vehicle_names):

            raise ValueError(
                "Duplicate vehicle names."
            )

        self.connections = list(connections)


    async def execute_concurrently(
        self,
        operation
    ):

        started = time.monotonic()

        async def execute(connection):

            vehicle_started = time.monotonic()

            result = {
                "vehicle_name": connection.vehicle_name,
                "instance_id": connection.instance_id,
                "success": False,
                "result": None,
                "error": None
            }

            try:

                outcome = await operation(connection)

                if not isinstance(outcome, dict):

                    raise ValueError(
                        "Operation must return a dictionary."
                    )

                result["result"] = outcome

                result["success"] = (
                    outcome.get("success") is True
                )

            except Exception as error:

                result["error"] = repr(error)

            finally:

                result["execution_seconds"] = (
                    time.monotonic() - vehicle_started
                )

            return result

        async with asyncio.TaskGroup() as group:

            tasks = [
                group.create_task(
                    execute(connection)
                )
                for connection in self.connections
            ]

        results = [
            task.result()
            for task in tasks
        ]

        successful = sum(
            result["success"]
            for result in results
        )

        return {
            "success": (
                successful == len(self.connections)
            ),
            "vehicle_count": len(self.connections),
            "successful_vehicles": successful,
            "failed_vehicles": (
                len(self.connections) - successful
            ),
            "vehicles": results,
            "execution_seconds": (
                time.monotonic() - started
            )
        }


    async def connect_all(self):

        async def connect(connection):

            return await connection.connect_with_retry()

        return await self.execute_concurrently(
            connect
        )

    async def wait_until_ready(
        self,
        timeout=60.0
    ):

        async def ready(connection):

            health = await connection.wait_until_ready(
                timeout=timeout
            )

            return {
                "success": True,
                "health": health
            }

        return await self.execute_concurrently(
            ready
        )


    async def collect_snapshots(self):

        async def snapshot(connection):

            return {
                "success": True,
                "snapshot": (
                    await connection.get_snapshot()
                )
            }

        return await self.execute_concurrently(
            snapshot
        )


    async def close_all(self):

        async def close(connection):

            await connection.close()

            return {
                "success": (
                    not connection.connected
                    and connection.system is None
                )
            }

        return await self.execute_concurrently(
            close
        )
