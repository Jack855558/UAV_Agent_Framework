
import asyncio
import time
from simulation.defenses.registry import DefenseRegistry
from simulation.flight.formation import FormationController

from simulation.communication.channel import (
    CommunicationChannel
)

from verification.formation_verifier import (
    FormationVerifier
)

from verification.flight_verifier import FlightVerifier


class CooperativeController:

    def __init__(
        self,
        connections,
        controllers,
        baselines,
        gazebo_verifier,
        channel=None,
        leader_name="x500_1", 
        defense=None
    ):

        if len(connections) != 3:

            raise ValueError(
                "Exactly three connections are required."
            )

        self.connections = {
            connection.vehicle_name: connection
            for connection in connections
        }

        if len(self.connections) != 3:

            raise ValueError(
                "Duplicate vehicle names."
            )

        if set(self.connections) != set(controllers):

            raise ValueError(
                "Controller identities do not match."
            )

        if set(self.connections) != set(baselines):

            raise ValueError(
                "Baseline identities do not match."
            )

        self.controllers = controllers.copy()

        self.leader_name = leader_name

        self.followers = [
            name
            for name in self.connections
            if name != leader_name
        ]

        self.formation = FormationController(
            baselines,
            leader_name=leader_name
        )

        self.verifier = FormationVerifier(
            leader_name=leader_name
        )

        self.gazebo_verifier = gazebo_verifier

        self.defense = (
            defense
            if defense is not None
            else DefenseRegistry().create()
        )

        self.defense_history = []

        self.channel = (
            channel
            if channel is not None
            else CommunicationChannel()
        )

        self.samples = []


    async def read_leader_position(self):

        connection = self.connections[
            self.leader_name
        ]

        telemetry = await connection.get_local_position()

        return self.formation.local_to_shared(
            self.leader_name,
            telemetry["position"]
        )


        
    async def update_follower(
        self,
        follower_name,
        message
    ):

        received = self.channel.deliver(
            message,
            follower_name
        )

        decision_time = time.monotonic()

        decision = self.defense.resolve(
            recipient=follower_name,
            message=received,
            now=decision_time
        )

        self.defense_history.append({
            "recipient": follower_name,
            "sequence": message["sequence"],
            "timestamp": decision_time,
            "message_received": received is not None,
            "received_message": (
                {
                    **received,
                    "position": received["position"].copy()
                }
                if received is not None
                else None
            ),
            "decision": decision
        })

        if decision["status"] == "hold":

            return {
                "success": False,
                "vehicle_name": follower_name,
                "message_received": received is not None,
                "command_attempted": False,
                "command_success": None,
                "status": (
                    "message_unavailable"
                    if received is None
                    else "defense_hold"
                ),
                "target": None,
                "defense_decision": decision
            }

        if decision["status"] not in {
            "received",
            "predicted"
        }:

            raise ValueError(
                "Unsupported defense decision."
            )

        target = self.formation.calculate_follower_target(
            follower_name,
            decision["position"]
        )

        controller = self.controllers[
            follower_name
        ]

        command = await controller.set_position_target(
            **target
        )

        command_success = (
            command.get("success") is True
        )

        return {
            "success": command_success,
            "vehicle_name": follower_name,
            "message_received": received is not None,
            "command_attempted": True,
            "command_success": command_success,
            "status": (
                "target_updated"
                if command_success
                else "command_failed"
            ),
            "sequence": message["sequence"],
            "target": target,
            "command": command,
            "defense_decision": decision
        }


    async def collect_ground_truth(self):

            positions = {}

            for name in self.connections:

                try:

                    positions[name] = await asyncio.to_thread(
                        self.gazebo_verifier.get_model_position,
                        name
                    )

                except Exception as error:

                    raise RuntimeError(
                        f"Ground-truth collection failed for "
                        f"{name}: {error}"
                    ) from error

            return positions

    async def step(
            self,
            formation_tolerance_m=1.0,
            minimum_separation_m=2.0
        ):

            started = time.monotonic()

            leader_position = (
                await self.read_leader_position()
            )

            message = self.channel.publish_position(
                self.leader_name,
                leader_position
            )

            follower_updates = await asyncio.gather(
                *[
                    self.update_follower(
                        follower,
                        message
                    )
                    for follower in self.followers
                ],
                return_exceptions=True
            )

            updates = {}

            for name, outcome in zip(
                self.followers,
                follower_updates
            ):

                if isinstance(outcome, Exception):

                    updates[name] = {
                        "success": False,
                        "error": repr(outcome)
                    }

                elif isinstance(outcome, BaseException):

                    raise outcome

                else:

                    updates[name] = outcome

            gazebo_positions = (
                await self.collect_ground_truth()
            )

            verification = self.verifier.evaluate(
                gazebo_positions,
                self.formation.get_formation_offsets(),
                tolerance_m=formation_tolerance_m,
                minimum_separation_m=minimum_separation_m
            )

            sample = {
                "timestamp": time.time(),
                "leader_position": leader_position,
                "message": message,
                "follower_updates": updates,
                "gazebo_positions": gazebo_positions,
                "formation": verification,
                "communication": (
                    self.channel.get_statistics()
                ),
                "collection_seconds": (
                    time.monotonic() - started
                )
            }

            self.samples.append(sample)

            return sample


    async def run(
            self,
            duration_seconds=10.0,
            update_interval_seconds=0.5,
            formation_tolerance_m=1.0,
            minimum_separation_m=2.0
        ):

            for name, value in (
                ("duration_seconds", duration_seconds),
                ("update_interval_seconds", update_interval_seconds),
                ("formation_tolerance_m", formation_tolerance_m),
                ("minimum_separation_m", minimum_separation_m)
            ):

                FlightVerifier.validate_number(
                    value,
                    name
                )

                if value <= 0:

                    raise ValueError(
                        f"{name} must be positive."
                    )

            self.samples.clear()

            self.channel.reset()

            self.defense.reset()
            self.defense_history.clear()

            started = time.monotonic()

            deadline = started + duration_seconds

            stop_reason = "duration_completed"

            while time.monotonic() < deadline:

                iteration_started = time.monotonic()

                sample = await self.step(
                    formation_tolerance_m,
                    minimum_separation_m
                )

                sample["elapsed_seconds"] = (
                    time.monotonic() - started
                )

                if not sample["formation"]["checks"][
                    "minimum_separation"
                ]:

                    stop_reason = "minimum_separation_violation"

                    break

                remaining = deadline - time.monotonic()

                if remaining <= 0:

                    break

                delay = max(
                    0.0,
                    update_interval_seconds
                    - (
                        time.monotonic()
                        - iteration_started
                    )
                )

                await asyncio.sleep(
                    min(delay, remaining)
                )

            return {
                "completed": (
                    stop_reason == "duration_completed"
                ),
                "stop_reason": stop_reason,
                "duration_seconds": (
                    time.monotonic() - started
                ),
                "sample_count": len(self.samples),
                "samples": list(self.samples),
                "communication": (
                    self.channel.get_statistics()
                )
            }
