
import argparse
import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path
from copy import deepcopy

from verification.scientific_verification_gate import (
    ScientificVerificationGate
)

from verification.defense_verifier import DefenseVerifier
from simulation.defenses.registry import DefenseRegistry

from experiments.run_swarm_mission import (
    CONFIGURATION as SWARM_CONFIGURATION,
    main as run_swarm
)

from simulation.flight.cooperative_mission import (
    CooperativeMission
)

from simulation.communication.channel import (
    CommunicationChannel
)

from simulation.communication.disturbance import (
    CommunicationDisturbance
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

    "defense": "none",

    "defense_configuration": {
        "name": "none"
    },

    "disturbance": {
        "mode": "healthy",
        "loss_probability": 0.0,
        "start_seconds": 0.0,
        "end_seconds": 5.0,
        "seed": 42
    }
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
        for name, vehicle
        in results["vehicles"].items()
    }

    disturbance = CommunicationDisturbance(
        **configuration["disturbance"]
    )

    channel = CommunicationChannel(
        disturbance
    )

    defense_configuration = configuration.get(
        "defense_configuration",
        {
            "name": configuration.get(
                "defense",
                "none"
            )
        }
    )

    requested_defense_configuration = deepcopy(
        defense_configuration
    )

    defense = DefenseRegistry().create(
        defense_configuration
    )

    if configuration.get(
        "defense",
        defense.name
    ) != defense.name:

        raise ValueError(
            "Defense configuration does not match "
            "the requested defense."
        )

    mission = CooperativeMission(
        swarm,
        gazebo_verifier,
        baselines,
        configuration,
        channel=channel,
        defense=defense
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

    actual_configuration = (
        mission.cooperative.defense.get_configuration()
    )

    defense_verification = (
        DefenseVerifier.verify_configuration(
            expected_configuration=requested_defense_configuration,
            actual_configuration=actual_configuration
        )
    )

    cooperative_results["stages"][
        "defense_configuration_verification"
    ] = defense_verification

    cooperative_results["defense_configuration"] = (
        actual_configuration
    )

    if not defense_verification["success"]:

        cooperative_results["experiment_valid"] = False

        cooperative_results["mission_error"] = (
            "Runtime defense configuration mismatch."
        )

        return {
            "success": False,
            "message": "Runtime defense configuration mismatch."
        }

    outcome = await mission.execute(
        cooperative_results
    )

    defense_verification = (
        DefenseVerifier.verify_configuration(
            expected_configuration=(
                requested_defense_configuration
            ),
            actual_configuration=(
                mission.cooperative.defense
                .get_configuration()
            )
        )
    )

    cooperative_results["stages"][
        "defense_configuration_post_verification"
    ] = defense_verification

    cooperative_results["defense_configuration"] = (
        defense_verification["actual_configuration"]
    )

    if not defense_verification["success"]:

        cooperative_results["experiment_valid"] = False

        cooperative_results["mission_error"] = (
            "Post-execution defense configuration mismatch."
        )

        outcome = {
            **outcome,
            "success": False,
            "message": (
                "Post-execution defense configuration mismatch."
            )
        }
    
    cooperative_results["stages"][
        "defense_configuration_verification"
    ] = defense_verification

    if not defense_verification["success"]:

        cooperative_results["experiment_valid"] = False

        cooperative_results["mission_error"] = (
            "Runtime defense configuration mismatch."
        )

        cooperative_results["defense_configuration"] = (
            mission.cooperative.defense
            .get_configuration()
        )

        return {
            "success": False,
            "message": (
                "Runtime defense configuration mismatch."
            )
        }

    destination_results = {
        vehicle["vehicle_name"]: vehicle
        for vehicle in cooperative_results[
            "stages"
        ].get(
            "destinations", {}
        ).get(
            "vehicles", []
        )
    }

    landing_results = {
        vehicle["vehicle_name"]: vehicle
        for vehicle in cooperative_results[
            "stages"
        ].get(
            "landing", {}
        ).get(
            "vehicles", []
        )
    }

    
    for name, vehicle in results["vehicles"].items():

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

        vehicle["stages"]["landing"] = (
            landing
        )

    scientific_verification = (
        ScientificVerificationGate().evaluate(
            results=cooperative_results,
            defense_configuration=(
                requested_defense_configuration
            ),
            baselines=baselines,
            leader_name=configuration["leader_name"]
        )
    )

    if scientific_verification["success"]:

        print(
            "PASS: Independent scientific verification"
        )

    else:

        print(
            "FAIL: Independent scientific verification"
        )

        outcome = {
            **outcome,
            "success": False,
            "message": (
                "Independent scientific verification failed."
            )
        }

    return outcome


def build_configuration(
    mode="healthy",
    loss_probability=0.3,
    start_seconds=0.0,
    end_seconds=5.0,
    seed=42,
    defense="none",
    max_prediction_seconds=3.0,
    max_speed_m_s=3.0,
    max_observation_gap_seconds=3.0
):

    disturbance = CommunicationDisturbance(
        mode=mode,
        loss_probability=(
            loss_probability
            if mode == "random_loss"
            else 0.0
        ),
        start_seconds=start_seconds,
        end_seconds=end_seconds,
        seed=seed
    )

    defense_configuration = {
        "name": defense
    }

    if defense == "predictive":

        defense_configuration.update({
            "max_prediction_seconds": (
                max_prediction_seconds
            ),
            "max_speed_m_s": (
                max_speed_m_s
            ),
            "max_observation_gap_seconds": (
                max_observation_gap_seconds
            )
        })

    defense_instance = DefenseRegistry().create(
        defense_configuration
    )

    configuration = {
        **CONFIGURATION,

        "communication_condition": mode,

        "disturbance": (
            disturbance.get_configuration()
        ),

        "defense": defense,

        "defense_configuration": (
            defense_instance.get_configuration()
        )
    }

    if (
        mode == "interruption"

        and end_seconds >= configuration[
            "cooperative_duration_seconds"
        ]
    ):

        raise ValueError(
            "Interruption must end before "
            "the cooperative mission ends."
        )

    return configuration


def parse_arguments():

    parser = argparse.ArgumentParser(
        description=(
            "Run a cooperative UAV swarm "
            "communication experiment."
        )
    )

    parser.add_argument(
        "--condition",
        choices=[
            "healthy",
            "random_loss",
            "interruption"
        ],
        default="healthy"
    )

    parser.add_argument(
        "--loss-probability",
        type=float,
        default=0.3
    )

    parser.add_argument(
        "--start",
        type=float,
        default=0.0
    )

    parser.add_argument(
        "--end",
        type=float,
        default=5.0
    )

    parser.add_argument(
        "--seed",
        type=int,
        default=42
    )

    parser.add_argument(
        "--defense",
        choices=DefenseRegistry().list_defenses(),
        default="none"
    )

    parser.add_argument(
        "--max-prediction-seconds",
        type=float,
        default=3.0
    )

    parser.add_argument(
        "--max-speed",
        type=float,
        default=3.0
    )

    parser.add_argument(
        "--max-observation-gap",
        type=float,
        default=3.0
    )

    return parser.parse_args()


async def main(configuration=None):

    if configuration is None:

        configuration = build_configuration()

    return await run_swarm(
        configuration=configuration,
        mission_executor=execute_cooperative_mission,
        result_writer=save_results
    )

if __name__ == "__main__":

    arguments = parse_arguments()

    configuration = build_configuration(
        mode=arguments.condition,
        loss_probability=arguments.loss_probability,
        start_seconds=arguments.start,
        end_seconds=arguments.end,
        seed=arguments.seed,
        defense=arguments.defense,
        max_prediction_seconds=(
            arguments.max_prediction_seconds
        ),
        max_speed_m_s=arguments.max_speed,
        max_observation_gap_seconds=(
            arguments.max_observation_gap
        )
    )

    success = asyncio.run(
        main(configuration)
    )

    raise SystemExit(
        0 if success else 1
    )