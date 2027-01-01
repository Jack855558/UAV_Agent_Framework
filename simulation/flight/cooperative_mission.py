
import asyncio

from simulation.flight.controller import FlightController
from verification.defense_metrics import DefenseMetrics

from simulation.flight.cooperative_controller import (
    CooperativeController
)

from verification.flight_verifier import FlightVerifier
from verification.swarm_metrics import SwarmMetrics

from experiments.run_single_uav_mission import (
    collect_observation,
    verify_altitude_observation,
    require_success
)

from experiments.test_single_uav_flight_live import (
    wait_for_verification
)

from verification.experiment_verifier import (
    ExperimentVerifier
)

from verification.recovery_metrics import (
    RecoveryMetrics
)

class CooperativeMission:

    
    def __init__(
        self,
        swarm,
        gazebo_verifier,
        baselines,
        configuration,
        channel=None,
        defense=None
    ):

        self.swarm = swarm

        self.gazebo_verifier = gazebo_verifier

        self.baselines = baselines

        self.configuration = configuration.copy()

        self.verifier = FlightVerifier()

        self.leader_name = configuration["leader_name"]

        self.controllers = {
            connection.vehicle_name:
                FlightController(connection)
            for connection in swarm.connections
        }

        self.cooperative = CooperativeController(
            swarm.connections,
            self.controllers,
            baselines,
            gazebo_verifier,
            channel=channel,
            leader_name=self.leader_name,
            defense=defense
        )


    async def takeoff_vehicle(self, connection):

        name = connection.vehicle_name

        controller = self.controllers[name]

        altitude = self.configuration[
            "target_altitude_m"
        ]

        require_success(
            await controller.configure_takeoff(
                altitude
            ),
            f"{name} takeoff configuration"
        )

        require_success(
            await controller.arm(),
            f"{name} arm"
        )

        async def check_armed():

            state = await connection.get_flight_state()

            return {
                "success": (
                    state["armed"] is True
                    and state["in_air"] is False
                ),
                "flight_state": state
            }

        require_success(
            await wait_for_verification(
                check_armed,
                timeout=15.0
            ),
            f"{name} arm verification"
        )

        require_success(
            await controller.takeoff(),
            f"{name} takeoff"
        )

        async def check_altitude():

            observation = await collect_observation(
                connection,
                self.gazebo_verifier,
                name
            )

            return verify_altitude_observation(
                self.baselines[name],
                observation,
                altitude,
                self.configuration[
                    "altitude_tolerance_m"
                ],
                self.configuration[
                    "ground_truth_tolerance_m"
                ]
            )

        verification = await wait_for_verification(
            check_altitude,
            timeout=self.configuration[
                "takeoff_timeout"
            ]
        )

        require_success(
            verification,
            f"{name} altitude verification"
        )

        return {
            "success": True,
            "verification": verification
        }


    async def start_position_control(self, connection):

        return await self.controllers[
            connection.vehicle_name
        ].start_position_control()


    async def stop_position_control(self, connection):

        return await self.controllers[
            connection.vehicle_name
        ].stop_position_control()


    async def land_vehicle(self, connection):

        name = connection.vehicle_name

        controller = self.controllers[name]

        command_error = None

        try:

            state = await connection.get_flight_state()

            if state["armed"] or state["in_air"]:

                require_success(
                    await controller.land(),
                    f"{name} landing command"
                )

        except Exception as error:

            command_error = repr(error)

            # Attempt landing even if the initial
            # flight-state query failed.

            try:

                require_success(
                    await controller.land(),
                    f"{name} recovery landing"
                )

            except Exception as recovery_error:

                return {
                    "success": False,
                    "error": command_error,
                    "recovery_error": repr(
                        recovery_error
                    )
                }

        async def check_landing():

            observation = await collect_observation(
                connection,
                self.gazebo_verifier,
                name
            )

            verification = self.verifier.verify_landing(
                observation["flight_state"]
            )

            relative_altitude = (
                observation["gazebo_position"]["z"]
                - self.baselines[name][
                    "gazebo_position"
                ]["z"]
            )

            grounded = (
                abs(relative_altitude)
                <= self.configuration[
                    "altitude_tolerance_m"
                ]
            )

            return {
                **verification,
                "success": (
                    verification["success"]
                    and grounded
                ),
                "gazebo_grounded": grounded,
                "observation": observation
            }

        verification = await wait_for_verification(
            check_landing,
            timeout=self.configuration[
                "landing_timeout"
            ]
        )

        return {
            "success": verification["success"],
            "verification": verification,
            "command_error": command_error
        }


    async def command_leader(self):

        baseline = self.baselines[
            self.leader_name
        ]["px4_position"]

        target = self.verifier.calculate_target_position(
            baseline,
            north_offset_m=self.configuration[
                "north_offset_m"
            ],
            east_offset_m=self.configuration[
                "east_offset_m"
            ],
            altitude_offset_m=self.configuration[
                "target_altitude_m"
            ]
        )

        command = await self.controllers[
            self.leader_name
        ].set_position_target(**target)

        return {
            "success": command.get("success") is True,
            "target": target,
            "command": command
        }


    async def verify_destinations(self):

        expected = {
            "north_m": self.configuration[
                "north_offset_m"
            ],
            "east_m": self.configuration[
                "east_offset_m"
            ],
            "down_m": -self.configuration[
                "target_altitude_m"
            ]
        }

        async def verify(connection):

            name = connection.vehicle_name

            observation = await collect_observation(
                connection,
                self.gazebo_verifier,
                name
            )

            result = self.verifier.verify_displacement(
                self.baselines[name],
                observation,
                expected,
                tolerance_m=self.configuration[
                    "destination_tolerance_m"
                ],
                agreement_tolerance_m=self.configuration[
                    "ground_truth_tolerance_m"
                ]
            )

            state = observation["flight_state"]

            airborne = (
                state["armed"] is True
                and state["in_air"] is True
            )

            return {
                **result,
                "success": (
                    result["success"]
                    and airborne
                ),
                "airborne": airborne,
                "observation": observation
            }

        return await self.swarm.execute_concurrently(
            verify
        )


    async def execute(self, results):

        stages = results.setdefault("stages", {})

        results["experiment_valid"] = False

        results["mission_performance"] = {
            "success": None,
            "checks": {}
        }

        flight_attempted = False

        offboard_attempted = False

        mission_success = False

        try:

            print("\nExecuting swarm takeoff...")

            flight_attempted = True

            stages["takeoff"] = (
                await self.swarm.execute_concurrently(
                    self.takeoff_vehicle
                )
            )

            require_success(
                stages["takeoff"],
                "Cooperative takeoff"
            )

            print("PASS: All UAVs airborne")

            print("\nStarting offboard control...")

            offboard_attempted = True

            stages["offboard_start"] = (
                await self.swarm.execute_concurrently(
                    self.start_position_control
                )
            )

            require_success(
                stages["offboard_start"],
                "Swarm offboard control"
            )

            print("PASS: All UAVs in position control")

            stages["leader_command"] = (
                await self.command_leader()
            )

            require_success(
                stages["leader_command"],
                "Leader movement command"
            )

            print("\nExecuting cooperative control...")

            duration = self.configuration[
                "cooperative_duration_seconds"
            ]

            control = await asyncio.wait_for(
                self.cooperative.run(
                    duration_seconds=duration,
                    update_interval_seconds=(
                        self.configuration[
                            "update_interval_seconds"
                        ]
                    ),
                    formation_tolerance_m=(
                        self.configuration[
                            "formation_tolerance_m"
                        ]
                    ),
                    minimum_separation_m=(
                        self.configuration[
                            "minimum_separation_m"
                        ]
                    )
                ),
                timeout=duration + 15.0
            )

            results["cooperative_control"] = control

            metrics = SwarmMetrics.summarize(
                control["samples"]
            )

            results["metrics"] = metrics

            stages["control_execution"] = {
                "success": (
                    control["completed"]
                    and control["sample_count"] >= 2
                ),
                "stop_reason": control["stop_reason"],
                "sample_count": control["sample_count"]
            }

            require_success(
                stages["control_execution"],
                "Cooperative control execution"
            )

            print("PASS: Cooperative control completed")

            stages["destinations"] = (
                await self.verify_destinations()
            )

            final_formation = (
                control["samples"][-1]["formation"]
            )

            communication = control["communication"]

            command_failures = sum(
                (
                    update.get("command_success") is False

                    or "error" in update

                    or update.get("status") == "command_failed"

                    or (
                        update.get("success") is not True

                        and update.get("status") not in {
                            "message_unavailable",
                            "defense_hold"
                        }
                    )
                )

                for sample in control["samples"]

                for update in sample[
                    "follower_updates"
                ].values()
            )

            channel = self.cooperative.channel

            disturbance_configuration = (
                channel.get_configuration()
            )

            results["disturbance_configuration"] = (
                disturbance_configuration
            )

            results["recipient_statistics"] = (
                channel.get_recipient_statistics()
            )

            stages["communication_verification"] = (
                ExperimentVerifier.verify_communication(
                    configuration=disturbance_configuration,
                    history=channel.history,
                    expected_recipients=(
                        self.cooperative.followers
                    ),
                    published_messages=(
                        communication[
                            "published_messages"
                        ]
                    )
                )
            )

            stages["experiment_verification"] = (
                ExperimentVerifier.verify_execution(
                    control,
                    stages[
                        "communication_verification"
                    ],
                    command_failures
                )
            )

            mission_checks = {
                "destinations": (
                    stages["destinations"]["success"]
                ),
                "final_formation": (
                    final_formation["success"]
                ),
                "minimum_separation": (
                    metrics["separation_violations"]
                    == 0
                ),
                "follower_commands": (
                    command_failures == 0
                )
            }

            results["mission_performance"] = {
                "success": all(
                    mission_checks.values()
                ),
                "checks": mission_checks
            }

            reference_time = 0.0

            if (
                disturbance_configuration["mode"]
                == "interruption"
            ):

                reference_time = (
                    disturbance_configuration[
                        "end_seconds"
                    ]
                )

            results["recovery_metrics"] = (
                RecoveryMetrics.calculate(
                    control["samples"],
                    disturbance_end_seconds=(
                        reference_time
                    )
                )
            )

            results["experiment_valid"] = (
                stages[
                    "experiment_verification"
                ]["success"]
            )

            if (
                disturbance_configuration["mode"]
                == "healthy"
            ):

                baseline_checks = {
                    **mission_checks,
                    "communication": (
                        communication["delivery_rate"]
                        == 1.0
                    )
                }

                stages["healthy_baseline"] = {
                    "success": all(
                        baseline_checks.values()
                    ),
                    "checks": baseline_checks,
                    "follower_command_failures": (
                        command_failures
                    )
                }

                mission_success = (
                    results["experiment_valid"]
                    and stages[
                        "healthy_baseline"
                    ]["success"]
                )

            else:

                mission_success = (
                    results["experiment_valid"]
                )

        except Exception as error:

            results["mission_error"] = repr(error)

        finally:

            if offboard_attempted:

                try:

                    stages["offboard_stop"] = (
                        await self.swarm.execute_concurrently(
                            self.stop_position_control
                        )
                    )

                except Exception as error:

                    stages["offboard_stop"] = {
                        "success": False,
                        "error": repr(error)
                    }

                mission_success = (
                    mission_success
                    and stages["offboard_stop"]["success"]
                )

            # Preserve experimental evidence after
            # attempting offboard shutdown and landing.

            try:

                results.setdefault(
                    "partial_samples",
                    list(self.cooperative.samples)
                )

                results["communication_history"] = list(
                    self.cooperative.channel.history
                )

                results["defense_history"] = list(
                    self.cooperative.defense_history
                )

                results["defense_configuration"] = (
                    self.cooperative.defense.get_configuration()
                )

                results["defense_metrics"] = (
                    DefenseMetrics.summarize(
                        results["defense_history"]
                    )
                )

                stages["evidence_collection"] = {
                    "success": True
                }

            except Exception as error:

                stages["evidence_collection"] = {
                    "success": False,
                    "error": repr(error)
                }

                results["experiment_valid"] = False

                mission_success = False

            if flight_attempted:

                try:

                    stages["landing"] = (
                        await self.swarm.execute_concurrently(
                            self.land_vehicle
                        )
                    )

                except Exception as error:

                    stages["landing"] = {
                        "success": False,
                        "error": repr(error)
                    }

                mission_success = (
                    mission_success
                    and stages["landing"]["success"]
                )

                lifecycle_success = (
            stages.get(
                "offboard_stop", {}
            ).get("success") is True
            and stages.get(
                "landing", {}
            ).get("success") is True
        )

        results["experiment_valid"] = (
            results["experiment_valid"]
            and lifecycle_success
        )

        results["mission_performance"][
            "landing_success"
        ] = stages.get(
            "landing", {}
        ).get("success")

        if (
            results["mission_performance"]["success"]
            is not None
        ):

            results["mission_performance"]["success"] = (
                results["mission_performance"]["success"]
                and stages.get(
                    "landing", {}
                ).get("success") is True
            )

        return {
            "success": mission_success
        }
