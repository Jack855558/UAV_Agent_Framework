
import asyncio
import math

from unittest.mock import (
    AsyncMock,
    MagicMock
)

import pytest

from simulation.communication.channel import (
    CommunicationChannel
)

from simulation.flight.cooperative_controller import (
    CooperativeController
)

from verification.swarm_metrics import SwarmMetrics


def position(north=0, east=0, down=0):

    return {
        "north_m": north,
        "east_m": east,
        "down_m": down
    }


def test_publish_position():

    channel = CommunicationChannel()

    message = channel.publish_position(
        "x500_1",
        position(5, 5, -5)
    )

    assert message["sender"] == "x500_1"

    assert message["sequence"] == 1

    assert message["position"] == position(5, 5, -5)


def test_message_sequence():

    channel = CommunicationChannel()

    messages = [
        channel.publish_position(
            "x500_1",
            position()
        )
        for _ in range(3)
    ]

    assert [
        message["sequence"]
        for message in messages
    ] == [1, 2, 3]


def test_message_position_copied():

    channel = CommunicationChannel()

    original = position()

    message = channel.publish_position(
        "x500_1",
        original
    )

    original["north_m"] = 100

    assert message["position"]["north_m"] == 0


def test_deliver_position():

    channel = CommunicationChannel()

    message = channel.publish_position(
        "x500_1",
        position()
    )

    delivered = channel.deliver(
        message,
        "x500_0"
    )

    assert delivered["recipient"] == "x500_0"

    assert delivered["sequence"] == 1


def test_recipient_message_isolation():

    channel = CommunicationChannel()

    message = channel.publish_position(
        "x500_1",
        position()
    )

    first = channel.deliver(
        message,
        "x500_0"
    )

    second = channel.deliver(
        message,
        "x500_2"
    )

    first["position"]["north_m"] = 100

    assert second["position"]["north_m"] == 0

    assert message["position"]["north_m"] == 0


def test_communication_statistics():

    channel = CommunicationChannel()

    message = channel.publish_position(
        "x500_1",
        position()
    )

    channel.deliver(message, "x500_0")

    channel.deliver(message, "x500_2")

    statistics = channel.get_statistics()

    assert statistics["published_messages"] == 1

    assert statistics["attempted_deliveries"] == 2

    assert statistics["successful_deliveries"] == 2

    assert statistics["delivery_rate"] == 1.0


def test_empty_communication_statistics():

    channel = CommunicationChannel()

    statistics = channel.get_statistics()

    assert statistics["attempted_deliveries"] == 0

    assert statistics["delivery_rate"] is None


def test_channel_reset():

    channel = CommunicationChannel()

    message = channel.publish_position(
        "x500_1",
        position()
    )

    channel.deliver(message, "x500_0")

    channel.reset()

    assert channel.sequence == 0

    assert channel.history == []


@pytest.mark.parametrize(
    "sender",
    ["", None, 123]
)
def test_invalid_sender(sender):

    channel = CommunicationChannel()

    with pytest.raises(ValueError):

        channel.publish_position(
            sender,
            position()
        )


def test_invalid_message_position():

    channel = CommunicationChannel()

    with pytest.raises(ValueError):

        channel.publish_position(
            "x500_1",
            position(north=float("nan"))
        )


@pytest.fixture
def cooperative():

    connections = []

    controllers = {}

    baselines = {}

    for index in range(3):

        name = f"x500_{index}"

        connection = MagicMock()

        connection.vehicle_name = name

        connection.get_local_position = AsyncMock(
            return_value={
                "position": position(5, 0, -5)
            }
        )

        connections.append(connection)

        controller = MagicMock()

        controller.set_position_target = AsyncMock(
            return_value={"success": True}
        )

        controllers[name] = controller

        baselines[name] = {
            "px4_position": position(),
            "gazebo_position": {
                "x": index * 5.0,
                "y": 0,
                "z": 0
            }
        }

    gazebo = MagicMock()

    def model_position(name):

        index = int(name.split("_")[-1])

        return {
            "x": index * 5.0,
            "y": 5.0,
            "z": 5.0
        }

    gazebo.get_model_position.side_effect = (
        model_position
    )

    return CooperativeController(
        connections,
        controllers,
        baselines,
        gazebo
    )


def test_cooperative_initialization(cooperative):

    assert cooperative.leader_name == "x500_1"

    assert cooperative.followers == [
        "x500_0",
        "x500_2"
    ]


def test_read_leader_position(cooperative):

    result = asyncio.run(
        cooperative.read_leader_position()
    )

    assert result == position(5, 5, -5)


def test_successful_control_step(cooperative):

    result = asyncio.run(
        cooperative.step()
    )

    assert result["formation"]["success"]

    assert result["communication"][
        "successful_deliveries"
    ] == 2

    assert len(cooperative.samples) == 1


def test_follower_targets(cooperative):

    asyncio.run(cooperative.step())

    for name in cooperative.followers:

        cooperative.controllers[
            name
        ].set_position_target.assert_awaited_once_with(
            north_m=5,
            east_m=0,
            down_m=-5
        )


def test_leader_not_commanded_by_followers(
    cooperative
):

    asyncio.run(cooperative.step())

    cooperative.controllers[
        "x500_1"
    ].set_position_target.assert_not_awaited()


def test_independent_ground_truth(cooperative):

    result = asyncio.run(
        cooperative.collect_ground_truth()
    )

    assert len(result) == 3

    assert result["x500_2"]["x"] == 10


def test_follower_command_failure(cooperative):

    cooperative.controllers[
        "x500_0"
    ].set_position_target.side_effect = (
        RuntimeError("Command failure")
    )

    result = asyncio.run(
        cooperative.step()
    )

    assert not result["follower_updates"][
        "x500_0"
    ]["success"]

    assert result["follower_updates"][
        "x500_2"
    ]["success"]

    assert len(cooperative.samples) == 1


def test_formation_degradation_recorded(
    cooperative
):

    def degraded_position(name):

        index = int(name.split("_")[-1])

        return {
            "x": index * 5,
            "y": 2 if index == 0 else 5,
            "z": 5
        }

    cooperative.gazebo_verifier.get_model_position.side_effect = (
        degraded_position
    )

    result = asyncio.run(
        cooperative.step()
    )

    assert not result["formation"]["success"]

    assert result["formation"][
        "maximum_formation_error_m"
    ] == 3


def test_cooperative_run(cooperative):

    result = asyncio.run(
        cooperative.run(
            duration_seconds=0.05,
            update_interval_seconds=0.01
        )
    )

    assert result["completed"]

    assert result["sample_count"] >= 1

    assert result["communication"][
        "delivery_rate"
    ] == 1.0


def test_separation_violation_stops_loop(
    cooperative
):

    cooperative.gazebo_verifier.get_model_position.side_effect = (
        lambda name: {
            "x": 0,
            "y": 5,
            "z": 5
        }
    )

    result = asyncio.run(
        cooperative.run(
            duration_seconds=1.0,
            update_interval_seconds=0.01
        )
    )

    assert not result["completed"]

    assert result["stop_reason"] == (
        "minimum_separation_violation"
    )

    assert result["sample_count"] == 1


@pytest.mark.parametrize(
    "duration",
    [0, -1, True, float("nan")]
)
def test_invalid_run_duration(
    cooperative,
    duration
):

    with pytest.raises(ValueError):

        asyncio.run(
            cooperative.run(
                duration_seconds=duration
            )
        )


def test_run_resets_previous_samples(cooperative):

    asyncio.run(cooperative.step())

    result = asyncio.run(
        cooperative.run(
            duration_seconds=0.03,
            update_interval_seconds=0.01
        )
    )

    assert result["sample_count"] == len(
        cooperative.samples
    )

    assert result["samples"][0]["message"][
        "sequence"
    ] == 1


def metric_sample(
    first_error,
    second_error,
    separation=5,
    accurate=True
):

    return {
        "collection_seconds": 0.1,
        "formation": {
            "checks": {
                "formation_accuracy": accurate,
                "minimum_separation": separation >= 2
            },
            "minimum_separation_m": separation,
            "followers": {
                "x500_0": {
                    "formation_error_m": first_error
                },
                "x500_2": {
                    "formation_error_m": second_error
                }
            }
        }
    }


def test_perfect_mission_metrics():

    result = SwarmMetrics.summarize([
        metric_sample(0, 0),
        metric_sample(0, 0)
    ])

    assert result["mean_formation_error_m"] == 0

    assert result["formation_rmse_m"] == 0

    assert result["formation_accuracy_rate"] == 1.0


def test_mean_formation_error():

    result = SwarmMetrics.summarize([
        metric_sample(1, 3),
        metric_sample(2, 2)
    ])

    assert result["mean_formation_error_m"] == 2


def test_maximum_formation_error():

    result = SwarmMetrics.summarize([
        metric_sample(1, 3),
        metric_sample(2, 2)
    ])

    assert result["maximum_formation_error_m"] == 3


def test_formation_rmse():

    result = SwarmMetrics.summarize([
        metric_sample(0, 2)
    ])

    assert result["formation_rmse_m"] == pytest.approx(
        math.sqrt(2)
    )


def test_formation_accuracy_rate():

    result = SwarmMetrics.summarize([
        metric_sample(0, 0),
        metric_sample(3, 0, accurate=False)
    ])

    assert result["formation_accuracy_rate"] == 0.5


def test_minimum_separation():

    result = SwarmMetrics.summarize([
        metric_sample(0, 0, separation=5),
        metric_sample(1, 1, separation=3)
    ])

    assert result["minimum_separation_m"] == 3


def test_separation_violations():

    result = SwarmMetrics.summarize([
        metric_sample(0, 0, separation=5),
        metric_sample(3, 3, separation=1)
    ])

    assert result["separation_violations"] == 1


def test_individual_follower_metrics():

    result = SwarmMetrics.summarize([
        metric_sample(1, 0),
        metric_sample(3, 0)
    ])

    assert result["followers"][
        "x500_0"
    ]["mean_error_m"] == 2

    assert result["followers"][
        "x500_2"
    ]["mean_error_m"] == 0


def test_empty_mission_metrics():

    with pytest.raises(ValueError):

        SwarmMetrics.summarize([])

def test_ground_truth_failure_identifies_vehicle(
    cooperative
):

    def model_position(name):

        if name == "x500_1":

            raise ValueError(
                "Model position not found."
            )

        return {
            "x": 0,
            "y": 0,
            "z": 5
        }

    cooperative.gazebo_verifier.get_model_position.side_effect = (
        model_position
    )

    with pytest.raises(
        RuntimeError,
        match="Ground-truth collection failed for x500_1"
    ):

        asyncio.run(
            cooperative.collect_ground_truth()
        )