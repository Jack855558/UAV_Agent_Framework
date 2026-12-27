
import asyncio
import json

from datetime import datetime, timezone
from pathlib import Path

from simulation.px4.connection import PX4Connection


async def main():

    connections = [
        PX4Connection(instance_id=i)
        for i in range(3)
    ]

    results = {
        "experiment": "swarm_connection_live",
        "success": False,
        "connections": [],
        "telemetry": [],
        "error": None,
        "cleanup_success": False
    }

    try:

        print("Connecting to three PX4 instances...")

        async with asyncio.TaskGroup() as group:

            tasks = [
                group.create_task(connection.connect())
                for connection in connections
            ]

        results["connections"] = [
            task.result()
            for task in tasks
        ]

        for result in results["connections"]:

            print(json.dumps(result, indent=4))

        print("\nWaiting for UAV readiness...")

        async with asyncio.TaskGroup() as group:

            for connection in connections:

                group.create_task(
                    connection.wait_until_ready(
                        timeout=60
                    )
                )

        print("\nCollecting swarm telemetry...")

        async with asyncio.TaskGroup() as group:

            tasks = [
                group.create_task(
                    connection.get_snapshot()
                )
                for connection in connections
            ]

        results["telemetry"] = [
            task.result()
            for task in tasks
        ]

        for snapshot in results["telemetry"]:

            print(json.dumps(snapshot, indent=4))

        checks = {
            "three_connections": (
                len(results["connections"]) == 3
            ),
            "all_connected": all(
                item["success"]
                for item in results["connections"]
            ),
            "unique_udp_ports": (
                len({
                    item["udp_port"]
                    for item in results["connections"]
                }) == 3
            ),
            "unique_grpc_ports": (
                len({
                    item["grpc_port"]
                    for item in results["connections"]
                }) == 3
            ),
            "three_telemetry_records": (
                len(results["telemetry"]) == 3
            ),
            "all_healthy": all(
                all(item["health"].values())
                for item in results["telemetry"]
            ),
            "all_disarmed": all(
                not item["flight_state"]["armed"]
                for item in results["telemetry"]
            ),
            "all_on_ground": all(
                not item["flight_state"]["in_air"]
                for item in results["telemetry"]
            )
        }

        results["checks"] = checks
        results["success"] = all(checks.values())

        print("\nVERIFICATION:")

        for name, success in checks.items():

            print(
                f"{name}: "
                f"{'PASS' if success else 'FAIL'}"
            )

    except Exception as error:

        results["error"] = repr(error)

        print("\nERROR:", repr(error))

    finally:

        cleanup = await asyncio.gather(
            *[
                connection.close()
                for connection in connections
            ],
            return_exceptions=True
        )

        results["cleanup_success"] = (
            not any(
                isinstance(item, BaseException)
                for item in cleanup
            )
            and all(
                not connection.connected
                and connection.system is None
                for connection in connections
            )
        )

        results["success"] = (
            results["success"]
            and results["cleanup_success"]
        )

        directory = Path("experiments/results")

        directory.mkdir(
            parents=True,
            exist_ok=True
        )

        timestamp = datetime.now(
            timezone.utc
        ).strftime("%Y%m%d_%H%M%S_%f")

        path = directory / (
            f"swarm_connection_live_{timestamp}.json"
        )

        with path.open("w") as file:

            json.dump(
                results,
                file,
                indent=4,
                default=str
            )

        print("\nCleanup:", results["cleanup_success"])
        print("Overall success:", results["success"])
        print("Results saved:", path)

    return results["success"]


if __name__ == "__main__":

    success = asyncio.run(main())

    raise SystemExit(0 if success else 1)
