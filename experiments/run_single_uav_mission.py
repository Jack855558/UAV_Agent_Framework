
import asyncio
import json
import math
import subprocess
import time

from datetime import datetime, timezone
from pathlib import Path
from simulation.flight.controller import FlightController
from simulation.coordinator import SimulationCoordinator
from simulation.px4.connection import PX4Connection
from simulation.gazebo.runtime_verifier import GazeboRuntimeVerifier
from verification.flight_verifier import FlightVerifier

from experiments.test_single_uav_flight_live import (
    wait_for_verification
)


CONFIGURATION = {
    "world_name": "single_uav_mission_lab",
    "vehicle_name": "x500_0",
    "vehicle_count": 1,
    "headless": False,
    "readiness_timeout": 60.0,
    "observation_duration_seconds": 5.0,
    "position_tolerance_m": 0.5, 
    "target_altitude_m": 5.0,
    "altitude_tolerance_m": 0.5,
    "hover_duration_seconds": 5.0,
    "takeoff_timeout": 45.0,
    "landing_timeout": 60.0,
    "ground_truth_tolerance_m": 0.5,
    "north_offset_m": 5.0,
    "east_offset_m": 0.0,
    "movement_timeout": 45.0,
    "destination_hover_seconds": 5.0,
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
        f"single_uav_mission_{timestamp}.json"
    )

    with path.open("w") as file:

        json.dump(
            results,
            file,
            indent=4,
            default=str
        )

    return path


def require_success(result, stage):

    if result.get("success") is not True:

        raise RuntimeError(
            f"{stage} failed."
        )


def get_mavsdk_processes():

    result = subprocess.run(
        ["pgrep", "-x", "mavsdk_server"],
        capture_output=True,
        text=True,
        timeout=5
    )

    if result.returncode == 1:

        return set()

    result.check_returncode()

    return {
        int(pid)
        for pid in result.stdout.split()
    }


def calculate_relative_altitudes(
    initial_px4,
    current_px4,
    initial_gazebo,
    current_gazebo
):

    px4_altitude = (
        initial_px4["down_m"]
        - current_px4["down_m"]
    )

    gazebo_altitude = (
        current_gazebo["z"]
        - initial_gazebo["z"]
    )

    if not all(
        math.isfinite(value)
        for value in (
            px4_altitude,
            gazebo_altitude
        )
    ):

        raise ValueError(
            "Altitude observations must be finite."
        )

    return {
        "px4_relative_altitude_m": px4_altitude,
        "gazebo_relative_altitude_m": gazebo_altitude,
        "altitude_discrepancy_m": abs(
            px4_altitude - gazebo_altitude
        )
    }


def verify_altitude_observation(
    baseline,
    observation,
    target_altitude_m,
    altitude_tolerance_m=0.5,
    ground_truth_tolerance_m=0.5
):

    verifier = FlightVerifier()

    verifier.validate_tolerance(
        ground_truth_tolerance_m
    )

    altitudes = calculate_relative_altitudes(
        baseline["px4_position"],
        observation["px4_position"],
        baseline["gazebo_position"],
        observation["gazebo_position"]
    )

    px4_verification = verifier.verify_altitude(
        target_altitude_m,
        altitudes["px4_relative_altitude_m"],
        altitude_tolerance_m
    )

    gazebo_verification = verifier.verify_altitude(
        target_altitude_m,
        altitudes["gazebo_relative_altitude_m"],
        altitude_tolerance_m
    )

    checks = {
        "px4_altitude": px4_verification["success"],
        "gazebo_altitude": gazebo_verification["success"],
        "altitude_agreement": (
            altitudes["altitude_discrepancy_m"]
            <= ground_truth_tolerance_m
        ),
        "armed": (
            observation["flight_state"].get("armed")
            is True
        ),
        "airborne": (
            observation["flight_state"].get("in_air")
            is True
        )
    }

    return {
        "success": all(checks.values()),
        "checks": checks,
        "failed_checks": [
            name
            for name, passed in checks.items()
            if not passed
        ],
        "altitudes": altitudes,
        "px4_verification": px4_verification,
        "gazebo_verification": gazebo_verification
    }

async def collect_observation(
    connection,
    gazebo_verifier,
    vehicle_name
):

    started = time.monotonic()

    px4_position = await connection.get_local_position()

    gazebo_position = await asyncio.to_thread(
        gazebo_verifier.get_model_position,
        vehicle_name
    )

    flight_state = await connection.get_flight_state()

    return {
        "timestamp": time.time(),
        "collection_seconds": (
            time.monotonic() - started
        ),
        "px4_position": px4_position["position"],
        "px4_velocity": px4_position["velocity"],
        "gazebo_position": gazebo_position,
        "flight_state": flight_state
    }


async def execute_horizontal_movement(
    controller,
    connection,
    gazebo_verifier,
    configuration,
    baseline,
    results
):

    verifier = FlightVerifier()

    stages = results["stages"]

    observations = results.setdefault(
        "movement_observations",
        []
    )

    north = configuration["north_offset_m"]

    east = configuration["east_offset_m"]

    altitude = configuration["target_altitude_m"]

    for name, value in (
        ("north_offset_m", north),
        ("east_offset_m", east)
    ):

        verifier.validate_number(value, name)

    distance = math.hypot(north, east)

    if not 0 < distance <= 10:

        raise ValueError(
            "Horizontal displacement must be "
            "greater than zero and at most 10 metres."
        )

    target = verifier.calculate_target_position(
        baseline["px4_position"],
        north_offset_m=north,
        east_offset_m=east,
        altitude_offset_m=altitude
    )

    expected_displacement = {
        "north_m": north,
        "east_m": east,
        "down_m": -altitude
    }

    async def check_destination():

        observation = await collect_observation(
            connection,
            gazebo_verifier,
            configuration["vehicle_name"]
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

        flight_state = observation["flight_state"]

        airborne = (
            flight_state["armed"] is True
            and flight_state["in_air"] is True
        )

        verification["airborne"] = airborne

        verification["success"] = (
            verification["success"]
            and airborne
        )

        observations.append({
            "observation": observation,
            "verification": verification
        })

        return verification

    control_attempted = False

    try:

        print("\nStarting offboard position control...")

        control_attempted = True

        stages["position_control_start"] = (
            await controller.start_position_control()
        )

        require_success(
            stages["position_control_start"],
            "Position control startup"
        )

        print("PASS: Offboard position control")

        print("\nSending destination target...")

        stages["movement_command"] = (
            await controller.set_position_target(
                **target
            )
        )

        require_success(
            stages["movement_command"],
            "Movement command"
        )

        stages["destination_verification"] = (
            await wait_for_verification(
                check_destination,
                timeout=configuration[
                    "movement_timeout"
                ]
            )
        )

        require_success(
            stages["destination_verification"],
            "Destination verification"
        )

        print("PASS: Destination reached")

        print("\nVerifying destination hold...")

        started = time.monotonic()

        deadline = (
            started
            + configuration[
                "destination_hover_seconds"
            ]
        )

        checks = []

        while True:

            verification = await check_destination()

            checks.append(verification)

            if time.monotonic() >= deadline:

                break

            await asyncio.sleep(0.5)

        stages["destination_hold"] = {
            "success": (
                len(checks) >= 2
                and all(
                    check["success"]
                    for check in checks
                )
            ),
            "duration_seconds": (
                time.monotonic() - started
            ),
            "sample_count": len(checks),
            "maximum_discrepancy_m": max(
                check["measurements"]["discrepancy_m"]
                for check in checks
            ),
            "checks": checks
        }

        require_success(
            stages["destination_hold"],
            "Destination hold"
        )

        print("PASS: Destination hold verified")

    finally:

        if control_attempted:

            try:

                stages["position_control_stop"] = (
                    await controller.stop_position_control()
                )

            except Exception as error:

                stages["position_control_stop"] = {
                    "success": False,
                    "error": repr(error)
                }

    require_success(
        stages["position_control_stop"],
        "Position control shutdown"
    )

    print("PASS: Offboard position control stopped")

    return {
        "success": True,
        "target": target,
        "expected_displacement": expected_displacement,
        "sample_count": len(observations)
    }

async def execute_flight_mission(
    connection,
    gazebo_verifier,
    configuration,
    baseline,
    results
):

    controller = FlightController(connection)

    verifier = FlightVerifier()

    stages = results["stages"]

    vehicle_name = configuration["vehicle_name"]

    target_altitude = configuration[
        "target_altitude_m"
    ]

    altitude_tolerance = configuration[
        "altitude_tolerance_m"
    ]

    ground_truth_tolerance = configuration[
        "ground_truth_tolerance_m"
    ]

    flight_observations = results.setdefault(
        "flight_observations",
        []
    )

    async def observe():

        observation = await collect_observation(
            connection,
            gazebo_verifier,
            vehicle_name
        )

        observation["relative_altitudes"] = (
            calculate_relative_altitudes(
                baseline["px4_position"],
                observation["px4_position"],
                baseline["gazebo_position"],
                observation["gazebo_position"]
            )
        )

        flight_observations.append(observation)

        return observation

    async def check_armed():

        state = await connection.get_flight_state()

        return {
            "success": (
                state["armed"] is True
                and state["in_air"] is False
            ),
            "flight_state": state
        }

    async def check_altitude():

        observation = await observe()

        return verify_altitude_observation(
            baseline,
            observation,
            target_altitude,
            altitude_tolerance,
            ground_truth_tolerance
        )

    async def check_landing():

        observation = await observe()

        verification = verifier.verify_landing(
            observation["flight_state"]
        )

        altitudes = observation[
            "relative_altitudes"
        ]

        gazebo_grounded = (
            abs(
                altitudes[
                    "gazebo_relative_altitude_m"
                ]
            ) <= altitude_tolerance
        )

        return {
            **verification,
            "success": (
                verification["success"]
                and gazebo_grounded
            ),
            "gazebo_grounded": gazebo_grounded,
            "observation": observation
        }

    arm_attempted = False

    landing_verified = False

    try:

        print("\nConfiguring takeoff...")

        stages["configure_takeoff"] = (
            await controller.configure_takeoff(
                target_altitude
            )
        )

        require_success(
            stages["configure_takeoff"],
            "Takeoff configuration"
        )

        print("\nArming UAV...")

        arm_attempted = True

        stages["arm_command"] = (
            await controller.arm()
        )

        require_success(
            stages["arm_command"],
            "Arm command"
        )

        stages["arm_verification"] = (
            await wait_for_verification(
                check_armed,
                timeout=15.0
            )
        )

        require_success(
            stages["arm_verification"],
            "Arm verification"
        )

        print("PASS: UAV armed")

        print("\nExecuting takeoff...")

        stages["takeoff_command"] = (
            await controller.takeoff()
        )

        require_success(
            stages["takeoff_command"],
            "Takeoff command"
        )

        stages["takeoff_verification"] = (
            await wait_for_verification(
                check_altitude,
                timeout=configuration[
                    "takeoff_timeout"
                ]
            )
        )

        require_success(
            stages["takeoff_verification"],
            "Takeoff verification"
        )

        print("PASS: Takeoff verified")

        print("\nVerifying hover...")

        hover_start = time.monotonic()

        hover_deadline = (
            hover_start
            + configuration[
                "hover_duration_seconds"
            ]
        )

        hover_samples = []

        altitude_checks = []

        expected_position = {
            **baseline["px4_position"],
            "down_m": (
                baseline["px4_position"]["down_m"]
                - target_altitude
            )
        }

        while time.monotonic() < hover_deadline:

            observation = await observe()

            hover_samples.append(
                observation["px4_position"]
            )

            altitude_checks.append(
                verify_altitude_observation(
                    baseline,
                    observation,
                    target_altitude,
                    altitude_tolerance,
                    ground_truth_tolerance
                )
            )

            await asyncio.sleep(0.5)

        if len(hover_samples) < 2:

            raise RuntimeError(
                "Insufficient hover observations."
            )

        hover_verification = verifier.verify_hover(
            expected_position,
            hover_samples,
            tolerance_m=configuration[
                "position_tolerance_m"
            ]
        )

        stages["hover_verification"] = {
            "success": (
                hover_verification["success"]
                and all(
                    check["success"]
                    for check in altitude_checks
                )
            ),
            "duration_seconds": (
                time.monotonic() - hover_start
            ),
            "position_verification": (
                hover_verification
            ),
            "altitude_checks": altitude_checks
        }

        require_success(
            stages["hover_verification"],
            "Hover verification"
        )

        print("PASS: Hover verified")

        stages["horizontal_movement"] = (
            await execute_horizontal_movement(
                controller,
                connection,
                gazebo_verifier,
                configuration,
                baseline,
                results
            )
        )

        require_success(
            stages["horizontal_movement"],
            "Horizontal movement"
        )

        print("PASS: Horizontal movement verified")

        print("\nLanding UAV...")

        stages["land_command"] = (
            await controller.land()
        )

        require_success(
            stages["land_command"],
            "Landing command"
        )

        stages["landing_verification"] = (
            await wait_for_verification(
                check_landing,
                timeout=configuration[
                    "landing_timeout"
                ]
            )
        )

        require_success(
            stages["landing_verification"],
            "Landing verification"
        )

        landing_verified = True

        print("PASS: Landing verified")

        return {
            "success": True,
            "message": (
                "Flight mission completed "
                "and verified."
            ),
            "sample_count": len(
                flight_observations
            )
        }

    finally:

        if arm_attempted and not landing_verified:

            print(
                "\nMission interrupted. "
                "Attempting recovery landing..."
            )

            recovery = {
                "attempted": True,
                "success": False
            }

            stages["recovery_landing"] = recovery

            try:

                state = (
                    await connection.get_flight_state()
                )

                if state["armed"] or state["in_air"]:

                    recovery["command"] = (
                        await controller.land()
                    )

                recovery["verification"] = (
                    await wait_for_verification(
                        check_landing,
                        timeout=configuration[
                            "landing_timeout"
                        ]
                    )
                )

                recovery["success"] = (
                    recovery["verification"]["success"]
                )

            except Exception as error:

                recovery["error"] = repr(error)

            print(
                "Recovery landing success:",
                recovery["success"]
            )

async def main():

    configuration = CONFIGURATION.copy()

    coordinator = SimulationCoordinator()

    connection = PX4Connection(instance_id=0)

    verifier = FlightVerifier()

    start_time = time.monotonic()

    initial_processes = None

    results = {
        "experiment": "single_uav_mission_lifecycle",
        "configuration": configuration,
        "success": False,
        "stages": {},
        "observations": [],
        "error": None,
        "cleanup": {}
    }

    try:

        initial_processes = get_mavsdk_processes()

        if initial_processes:

            raise RuntimeError(
                "Existing MAVSDK processes detected. "
                "Start with a clean simulation environment."
            )

        print("\nStarting simulation...")

        startup = coordinator.start(
            world_name=configuration["world_name"],
            headless=configuration["headless"],
            readiness_timeout=configuration[
                "readiness_timeout"
            ]
        )

        results["stages"]["startup"] = startup

        require_success(startup, "Startup")

        print("PASS: Simulation startup")

        print("\nConnecting to PX4...")

        connected = await connection.connect()

        results["stages"]["connection"] = connected

        require_success(connected, "Connection")

        await connection.wait_until_ready(
            timeout=60.0
        )

        print("PASS: PX4 connection and readiness")

        print("\nVerifying simulation infrastructure...")

        infrastructure = coordinator.verify_simulation(
            expected_world=configuration["world_name"],
            expected_vehicle=configuration["vehicle_name"],
            expected_count=configuration["vehicle_count"]
        )

        results["stages"]["infrastructure"] = (
            infrastructure
        )

        require_success(
            infrastructure,
            "Infrastructure verification"
        )

        print("PASS: Infrastructure verification")

        status = coordinator.get_status()

        results["simulation_status"] = status

        gazebo_verifier = GazeboRuntimeVerifier(
            partition=status["partition"]
        )

        async def check_preflight():

            snapshot = await connection.get_snapshot()

            verification = verifier.verify_preflight(
                snapshot
            )

            return {
                **verification,
                "snapshot": snapshot
            }

        print("\nVerifying preflight conditions...")

        preflight = await wait_for_verification(
            check_preflight,
            timeout=60.0
        )

        results["stages"]["preflight"] = preflight

        require_success(
            preflight,
            "Preflight verification"
        )

        print("PASS: Preflight verification")

        print("\nCollecting baseline observations...")

        baseline = await collect_observation(
            connection,
            gazebo_verifier,
            configuration["vehicle_name"]
        )

        results["baseline"] = baseline

        observation_deadline = (
            time.monotonic()
            + configuration[
                "observation_duration_seconds"
            ]
        )

        while time.monotonic() < observation_deadline:

            observation = await collect_observation(
                connection,
                gazebo_verifier,
                configuration["vehicle_name"]
            )

            altitudes = calculate_relative_altitudes(
                baseline["px4_position"],
                observation["px4_position"],
                baseline["gazebo_position"],
                observation["gazebo_position"]
            )

            observation["relative_altitudes"] = (
                altitudes
            )

            results["observations"].append(
                observation
            )

            await asyncio.sleep(0.5)

        observations = results["observations"]

        if len(observations) < 2:

            raise RuntimeError(
                "Insufficient baseline observations."
            )

        position_verification = verifier.verify_hover(
            baseline["px4_position"],
            [
                observation["px4_position"]
                for observation in observations
            ],
            tolerance_m=configuration[
                "position_tolerance_m"
            ]
        )

        results["stages"]["stationary_position"] = (
            position_verification
        )

        maximum_discrepancy = max(
            observation["relative_altitudes"][
                "altitude_discrepancy_m"
            ]
            for observation in observations
        )

        all_on_ground = all(
            observation["flight_state"]["in_air"]
            is False
            and observation["flight_state"]["armed"]
            is False
            for observation in observations
        )

        ground_truth_verification = {
            "success": (
                maximum_discrepancy
                <= configuration["position_tolerance_m"]
                and all_on_ground
            ),
            "maximum_altitude_discrepancy_m": (
                maximum_discrepancy
            ),
            "all_on_ground_and_disarmed": all_on_ground,
            "sample_count": len(observations)
        }

        results["stages"]["ground_truth"] = (
            ground_truth_verification
        )

        require_success(
            position_verification,
            "Stationary position verification"
        )

        require_success(
            ground_truth_verification,
            "Ground-truth verification"
        )

        print("PASS: Stationary position verification")
        print("PASS: Ground-truth verification")

        print("\nStarting verified flight mission...")

        mission = await execute_flight_mission(
            connection,
            gazebo_verifier,
            configuration,
            baseline,
            results
        )

        results["stages"]["flight_mission"] = mission

        require_success(
            mission,
            "Flight mission"
        )

        print("PASS: Complete flight mission")

        results["success"] = True

    except Exception as error:

        results["error"] = repr(error)

        print("\nERROR:", repr(error))

    finally:

        print("\nCleaning up experiment...")

        try:

            await connection.close()

            results["cleanup"]["connection_closed"] = (
                not connection.connected
                and connection.system is None
            )

        except Exception as error:

            results["cleanup"]["connection_closed"] = False

            results["cleanup"]["connection_error"] = (
                repr(error)
            )

        try:

            coordinator.stop()

            results["cleanup"]["simulation_stopped"] = (
                not coordinator.is_running()
            )

        except Exception as error:

            results["cleanup"]["simulation_stopped"] = False

            results["cleanup"]["simulation_error"] = (
                repr(error)
            )

        try:

            remaining_processes = get_mavsdk_processes()

            results["cleanup"]["remaining_mavsdk_pids"] = (
                sorted(remaining_processes)
            )

            results["cleanup"]["mavsdk_released"] = (
                initial_processes is not None
                and not remaining_processes.difference(
                    initial_processes
                )
            )

        except Exception as error:

            results["cleanup"]["mavsdk_released"] = False

            results["cleanup"]["process_check_error"] = (
                repr(error)
            )

        cleanup_success = all(
            results["cleanup"].get(name) is True
            for name in (
                "connection_closed",
                "simulation_stopped",
                "mavsdk_released"
            )
        )

        results["cleanup_success"] = cleanup_success

        results["success"] = (
            results["success"]
            and cleanup_success
        )

        results["execution_seconds"] = (
            time.monotonic() - start_time
        )

        path = save_results(results)

        print("\nCleanup success:", cleanup_success)
        print("Overall success:", results["success"])
        print("Results saved:", path)

    return results["success"]


if __name__ == "__main__":

    success = asyncio.run(main())

    raise SystemExit(0 if success else 1)
