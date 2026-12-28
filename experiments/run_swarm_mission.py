
import asyncio
import json
import time

from datetime import datetime, timezone
from pathlib import Path

from simulation.coordinator import SimulationCoordinator
from simulation.px4.connection import PX4Connection
from simulation.flight.swarm_controller import SwarmController

from simulation.gazebo.runtime_verifier import (
    GazeboRuntimeVerifier
)

from verification.flight_verifier import FlightVerifier

from experiments.test_single_uav_flight_live import (
    wait_for_verification
)

from experiments.run_single_uav_mission import (
    CONFIGURATION as SINGLE_UAV_CONFIGURATION,
    collect_observation,
    execute_flight_mission,
    get_mavsdk_processes,
    require_success
)


CONFIGURATION = {
    **SINGLE_UAV_CONFIGURATION,
    "world_name": "swarm_mission_lab",
    "vehicle_count": 3,
    "spacing_m": 5.0,
    "headless": False,
    "readiness_timeout": 90.0
}


def save_results(results):

    directory = Path("experiments/results")

    directory.mkdir(
        parents=True,
        exist_ok=True
    )

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d_%H%M%S_%f")

    path = directory / (
        f"swarm_mission_{timestamp}.json"
    )

    with path.open("w") as file:

        json.dump(
            results,
            file,
            indent=4,
            default=str
        )

    return path


def build_vehicle_configuration(
    configuration,
    connection
):

    return {
        **configuration,
        "vehicle_name": connection.vehicle_name,
        "vehicle_count": 1,
        "instance_id": connection.instance_id
    }


async def prepare_vehicle(
    connection,
    gazebo_verifier,
    configuration,
    vehicle_results
):

    verifier = FlightVerifier()

    stages = vehicle_results["stages"]

    async def check_preflight():

        snapshot = await connection.get_snapshot()

        verification = verifier.verify_preflight(
            snapshot
        )

        return {
            **verification,
            "snapshot": snapshot
        }

    stages["preflight"] = (
        await wait_for_verification(
            check_preflight,
            timeout=configuration[
                "readiness_timeout"
            ]
        )
    )

    require_success(
        stages["preflight"],
        f"{connection.vehicle_name} preflight"
    )

    baseline = await collect_observation(
        connection,
        gazebo_verifier,
        connection.vehicle_name
    )

    vehicle_results["baseline"] = baseline

    observations = vehicle_results.setdefault(
        "observations",
        []
    )

    deadline = (
        time.monotonic()
        + configuration[
            "observation_duration_seconds"
        ]
    )

    expected_displacement = {
        "north_m": 0.0,
        "east_m": 0.0,
        "down_m": 0.0
    }

    while True:

        observation = await collect_observation(
            connection,
            gazebo_verifier,
            connection.vehicle_name
        )

        verification = verifier.verify_displacement(
            baseline,
            observation,
            expected_displacement,
            tolerance_m=configuration[
                "position_tolerance_m"
            ],
            agreement_tolerance_m=configuration[
                "ground_truth_tolerance_m"
            ]
        )

        grounded = (
            observation["flight_state"]["armed"]
            is False
            and observation["flight_state"]["in_air"]
            is False
        )

        observations.append({
            "observation": observation,
            "verification": verification,
            "grounded": grounded
        })

        if time.monotonic() >= deadline:

            break

        await asyncio.sleep(0.5)

    stages["stationary_verification"] = {
        "success": (
            len(observations) >= 2
            and all(
                sample["verification"]["success"]
                and sample["grounded"]
                for sample in observations
            )
        ),
        "sample_count": len(observations)
    }

    require_success(
        stages["stationary_verification"],
        f"{connection.vehicle_name} stationary verification"
    )

    return {
        "success": True,
        "vehicle_name": connection.vehicle_name
    }


async def execute_vehicle_mission(
    connection,
    gazebo_verifier,
    configuration,
    vehicle_results
):

    vehicle_configuration = (
        build_vehicle_configuration(
            configuration,
            connection
        )
    )

    vehicle_results["configuration"] = (
        vehicle_configuration
    )

    vehicle_results["mission_started_at"] = (
        time.time()
    )

    started = time.monotonic()

    try:

        mission = await execute_flight_mission(
            connection,
            gazebo_verifier,
            vehicle_configuration,
            vehicle_results["baseline"],
            vehicle_results
        )

        vehicle_results["stages"]["flight_mission"] = (
            mission
        )

        require_success(
            mission,
            connection.vehicle_name
        )

        vehicle_results["success"] = True

        return mission

    except Exception as error:

        vehicle_results["success"] = False

        vehicle_results["error"] = repr(error)

        raise

    finally:

        vehicle_results["mission_finished_at"] = (
            time.time()
        )

        vehicle_results["mission_duration_seconds"] = (
            time.monotonic() - started
        )


def summarize_missions(vehicle_results):

    vehicles = list(vehicle_results.values())

    successful = sum(
        vehicle.get("success") is True
        for vehicle in vehicles
    )

    count = len(vehicles)

    return {
        "success": (
            count > 0
            and successful == count
        ),
        "vehicle_count": count,
        "successful_vehicles": successful,
        "failed_vehicles": count - successful,
        "completion_rate": (
            successful / count
            if count else 0.0
        )
    }


async def main(
    configuration=None,
    mission_executor=None,
    result_writer=None
):

    configuration = (
        CONFIGURATION.copy()
        if configuration is None
        else configuration.copy()
    )

    result_writer = (
        save_results
        if result_writer is None
        else result_writer
    )

    coordinator = SimulationCoordinator()

    connections = [
        PX4Connection(instance_id=index)
        for index in range(
            configuration["vehicle_count"]
        )
    ]

    swarm = SwarmController(connections)

    started = time.monotonic()

    initial_processes = None

    results = {
        "experiment": "concurrent_swarm_mission",
        "configuration": configuration,
        "success": False,
        "error": None,
        "stages": {},
        "vehicles": {
            connection.vehicle_name: {
                "vehicle_name": connection.vehicle_name,
                "instance_id": connection.instance_id,
                "success": False,
                "error": None,
                "stages": {},
                "observations": []
            }
            for connection in connections
        },
        "cleanup": {}
    }

    stages = results["stages"]

    try:

        initial_processes = get_mavsdk_processes()

        if initial_processes:

            raise RuntimeError(
                "Existing MAVSDK processes detected."
            )

        print("\nStarting swarm simulation...")

        stages["startup"] = coordinator.start_swarm(
            world_name=configuration["world_name"],
            vehicle_count=configuration["vehicle_count"],
            spacing_m=configuration["spacing_m"],
            headless=configuration["headless"],
            readiness_timeout=configuration[
                "readiness_timeout"
            ]
        )

        require_success(
            stages["startup"],
            "Swarm startup"
        )

        print("PASS: Swarm simulation startup")

        stages["infrastructure"] = (
            coordinator.verify_swarm(
                expected_world=configuration["world_name"],
                expected_count=configuration["vehicle_count"],
                expected_spacing=configuration["spacing_m"]
            )
        )

        require_success(
            stages["infrastructure"],
            "Swarm infrastructure"
        )

        print("PASS: Swarm infrastructure")

        status = coordinator.get_swarm_status()

        results["simulation_status"] = status

        gazebo_verifier = GazeboRuntimeVerifier(
            partition=status["partition"]
        )

        print("\nConnecting all UAVs...")

        stages["connections"] = (
            await swarm.connect_all()
        )

        require_success(
            stages["connections"],
            "Swarm connections"
        )

        print("PASS: All UAVs connected")

        stages["readiness"] = (
            await swarm.wait_until_ready(
                timeout=configuration[
                    "readiness_timeout"
                ]
            )
        )

        require_success(
            stages["readiness"],
            "Swarm readiness"
        )

        print("PASS: All UAVs ready")

        async def prepare(connection):

            return await prepare_vehicle(
                connection,
                gazebo_verifier,
                configuration,
                results["vehicles"][
                    connection.vehicle_name
                ]
            )

        print("\nPreparing all UAVs...")

        stages["preparation"] = (
            await swarm.execute_concurrently(
                prepare
            )
        )

        require_success(
            stages["preparation"],
            "Swarm preparation"
        )

        print("PASS: All UAVs prepared")

        async def mission(connection):

            return await execute_vehicle_mission(
                connection,
                gazebo_verifier,
                configuration,
                results["vehicles"][
                    connection.vehicle_name
                ]
            )

        if mission_executor is None:

            print("\nExecuting concurrent missions...")

            stages["missions"] = (
                await swarm.execute_concurrently(
                    mission
                )
            )

            results["summary"] = summarize_missions(
                results["vehicles"]
            )

            require_success(
                stages["missions"],
                "Concurrent missions"
            )

            require_success(
                results["summary"],
                "Swarm mission summary"
            )

        else:

            print("\nExecuting custom swarm mission...")

            stages["missions"] = (
                await mission_executor(
                    swarm,
                    gazebo_verifier,
                    configuration,
                    results
                )
            )

            require_success(
                stages["missions"],
                "Custom swarm mission"
            )

        results["success"] = True

        print("PASS: Swarm mission completed")

    except Exception as error:

        results["error"] = repr(error)

        print("\nERROR:", repr(error))

    finally:

        print("\nCleaning up swarm experiment...")

        try:

            results["cleanup"]["connections"] = (
                await swarm.close_all()
            )

        except Exception as error:

            results["cleanup"]["connections"] = {
                "success": False,
                "error": repr(error)
            }

        try:

            coordinator.stop()

            results["cleanup"]["simulation_stopped"] = (
                not coordinator.is_running()
            )

        except Exception as error:

            results["cleanup"]["simulation_stopped"] = (
                False
            )

            results["cleanup"]["simulation_error"] = (
                repr(error)
            )

        try:

            remaining = get_mavsdk_processes()

            results["cleanup"]["remaining_mavsdk_pids"] = (
                sorted(remaining)
            )

            results["cleanup"]["mavsdk_released"] = (
                initial_processes is not None
                and not remaining.difference(
                    initial_processes
                )
            )

        except Exception as error:

            results["cleanup"]["mavsdk_released"] = (
                False
            )

            results["cleanup"]["process_error"] = (
                repr(error)
            )

        cleanup_success = (
            results["cleanup"]["connections"][
                "success"
            ] is True
            and results["cleanup"][
                "simulation_stopped"
            ] is True
            and results["cleanup"][
                "mavsdk_released"
            ] is True
        )

        results["cleanup_success"] = cleanup_success

        results["success"] = (
            results["success"]
            and cleanup_success
        )

        if "cooperative_mission" in results:

            cooperative = results[
                "cooperative_mission"
            ]

            cooperative["experiment_valid"] = (
                cooperative.get(
                    "experiment_valid", False
                )
                and cleanup_success
            )

            results["experiment_valid"] = (
                cooperative["experiment_valid"]
            )

        results["summary"] = summarize_missions(
            results["vehicles"]
        )

        results["execution_seconds"] = (
            time.monotonic() - started
        )

        path = result_writer(results)

        print("\nSwarm mission summary:")

        print(json.dumps(
            results["summary"],
            indent=4
        ))

        print("Cleanup success:", cleanup_success)

        print("Overall success:", results["success"])

        print("Results saved:", path)

    return results["success"]


if __name__ == "__main__":

    success = asyncio.run(main())

    raise SystemExit(
        0 if success else 1
    )
