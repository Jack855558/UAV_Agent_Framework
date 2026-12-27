
import asyncio
import json

from datetime import datetime, timezone
from pathlib import Path

from experiments.run_swarm_mission import (
    CONFIGURATION as SWARM_CONFIGURATION,
    main as run_swarm
)

from simulation.flight.cooperative_mission import (
    CooperativeMission
)


CONFIGURATION = {
    **SWARM_CONFIGURATION,
    "world_name": "cooperative_swarm_lab",
    "leader_name": "x500_1",
    "cooperative_duration_seconds": 30.0,
    "update_interval_seconds": 0.5,
    "formation_tolerance_m": 1.0,
    "minimum_separation_m": 2.0,
    "destination_tolerance_m": 1.0,
    "communication_condition": "healthy",
    "defense": "none"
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
        f"cooperative_mission_{timestamp}.json"
    )

    with path.open("w") as file:

        json.dump(
            results,
            file,
            indent=4,
            default=str
        )

    return path


async def execute_cooperative_mission(
    swarm,
    gazebo_verifier,
    configuration,
    results
):

    results["experiment"] = (
        "cooperative_swarm_mission"
    )

    baselines = {
        name: vehicle["baseline"]
        for name, vehicle in results[
            "vehicles"
        ].items()
    }

    mission = CooperativeMission(
        swarm,
        gazebo_verifier,
        baselines,
        configuration
    )

    cooperative_results = {
        "stages": {},
        "mission_error": None,
        "formation_offsets": (
            mission.cooperative.formation
            .get_formation_offsets()
        )
    }

    results["cooperative_mission"] = (
        cooperative_results
    )

    outcome = await mission.execute(
        cooperative_results
    )

    destination_results = {
        vehicle["vehicle_name"]: vehicle
        for vehicle in cooperative_results[
            "stages"
        ].get(
            "destinations", {}
        ).get("vehicles", [])
    }

    landing_results = {
        vehicle["vehicle_name"]: vehicle
        for vehicle in cooperative_results[
            "stages"
        ].get(
            "landing", {}
        ).get("vehicles", [])
    }

    for name, vehicle in results[
        "vehicles"
    ].items():

        destination = destination_results.get(
            name, {}
        )

        landing = landing_results.get(
            name, {}
        )

        vehicle["success"] = (
            destination.get("success") is True
            and landing.get("success") is True
        )

        vehicle["stages"]["destination"] = (
            destination
        )

        vehicle["stages"]["landing"] = landing

    return outcome


async def main():

    return await run_swarm(
        configuration=CONFIGURATION,
        mission_executor=execute_cooperative_mission,
        result_writer=save_results
    )


if __name__ == "__main__":

    success = asyncio.run(main())

    raise SystemExit(
        0 if success else 1
    )
