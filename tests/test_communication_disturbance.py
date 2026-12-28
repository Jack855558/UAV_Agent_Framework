
import asyncio

from unittest.mock import AsyncMock, MagicMock

import pytest

from simulation.communication.disturbance import (
    CommunicationDisturbance
)

from simulation.communication.channel import (
    CommunicationChannel
)

from simulation.flight.cooperative_controller import (
    CooperativeController
)


def position(north=0, east=0, down=0):

    return {
        "north_m": north,
        "east_m": east,
        "down_m": down
    }


def test_healthy_disturbance():

    disturbance = CommunicationDisturbance()

    for elapsed in range(30):

        result = disturbance.evaluate(elapsed)

        assert result["delivered"]

        assert result["reason"] is None


def test_zero_probability_loss():

    disturbance = CommunicationDisturbance(
        mode="random_loss",
        loss_probability=0.0
    )

    assert all(
        disturbance.evaluate(i)["delivered"]
        for i in range(100)
    )


def test_complete_probability_loss():

    disturbance = CommunicationDisturbance(
        mode="random_loss",
        loss_probability=1.0
    )

    assert all(
        not disturbance.evaluate(i)["delivered"]
        for i in range(100)
    )


def test_random_loss_reason():

    disturbance = CommunicationDisturbance(
        mode="random_loss",
        loss_probability=1.0
    )

    result = disturbance.evaluate(0)

    assert result["reason"] == "random_loss"


def test_seeded_loss_reproducibility():

    first = CommunicationDisturbance(
        mode="random_loss",
        loss_probability=0.5,
        seed=42
    )

    second = CommunicationDisturbance(
        mode="random_loss",
        loss_probability=0.5,
        seed=42
    )

    assert [
        first.evaluate(i)
        for i in range(100)
    ] == [
        second.evaluate(i)
        for i in range(100)
    ]


def test_random_loss_reset():

    disturbance = CommunicationDisturbance(
        mode="random_loss",
        loss_probability=0.5,
        seed=42
    )

    first = [
        disturbance.evaluate(i)
        for i in range(100)
    ]

    disturbance.reset()

    second = [
        disturbance.evaluate(i)
        for i in range(100)
    ]

    assert first == second


@pytest.mark.parametrize(
    "elapsed,delivered",
    [
        (0.0, True),
        (4.99, True),
        (5.0, False),
        (7.5, False),
        (9.99, False),
        (10.0, True),
        (15.0, True)
    ]
)
def test_interruption_boundaries(
    elapsed,
    delivered
):

    disturbance = CommunicationDisturbance(
        mode="interruption",
        start_seconds=5.0,
        end_seconds=10.0
    )

    assert (
        disturbance.evaluate(elapsed)["delivered"]
        is delivered
    )


def test_interruption_reason():

    disturbance = CommunicationDisturbance(
        mode="interruption",
        start_seconds=5,
        end_seconds=10
    )

    result = disturbance.evaluate(7)

    assert result["reason"] == (
        "communication_interruption"
    )


def test_invalid_disturbance_mode():

    with pytest.raises(ValueError):

        CommunicationDisturbance(
            mode="unsupported"
        )


@pytest.mark.parametrize(
    "probability",
    [-0.1, 1.1, True, float("nan")]
)
def test_invalid_loss_probability(probability):

    with pytest.raises(ValueError):

        CommunicationDisturbance(
            loss_probability=probability
        )


@pytest.mark.parametrize(
    "start,end",
    [
        (-1, 5),
        (5, 5),
        (10, 5)
    ]
)
def test_invalid_interruption_window(start, end):

    with pytest.raises(ValueError):

        CommunicationDisturbance(
            start_seconds=start,
            end_seconds=end
        )


@pytest.mark.parametrize(
    "seed",
    [True, 1.5, "42", None]
)
def test_invalid_seed(seed):

    with pytest.raises(ValueError):

        CommunicationDisturbance(seed=seed)


def test_invalid_elapsed_time():

    disturbance = CommunicationDisturbance()

    with pytest.raises(ValueError):

        disturbance.evaluate(-1)


def test_disturbance_configuration():

    disturbance = CommunicationDisturbance(
        mode="random_loss",
        loss_probability=0.3,
        seed=123
    )

    configuration = disturbance.get_configuration()

    assert configuration["mode"] == "random_loss"

    assert configuration["loss_probability"] == 0.3

    assert configuration["seed"] == 123


def test_channel_healthy_default():

    channel = CommunicationChannel()

    message = channel.publish_position(
        "x500_1",
        position()
    )

    assert channel.deliver(
        message,
        "x500_0"
    ) is not None


def test_channel_omits_message():

    channel = CommunicationChannel(
        CommunicationDisturbance(
            mode="random_loss",
            loss_probability=1.0
        )
    )

    message = channel.publish_position(
        "x500_1",
        position()
    )

    assert channel.deliver(
        message,
        "x500_0"
    ) is None


def test_failed_delivery_recorded():

    channel = CommunicationChannel(
        CommunicationDisturbance(
            mode="random_loss",
            loss_probability=1.0
        )
    )

    message = channel.publish_position(
        "x500_1",
        position()
    )

    channel.deliver(message, "x500_0")

    record = channel.history[0]

    assert record["delivered"] is False

    assert record["reason"] == "random_loss"

    assert record["sequence"] == 1


def test_failed_delivery_statistics():

    channel = CommunicationChannel(
        CommunicationDisturbance(
            mode="random_loss",
            loss_probability=1.0
        )
    )

    message = channel.publish_position(
        "x500_1",
        position()
    )

    channel.deliver(message, "x500_0")

    channel.deliver(message, "x500_2")

    statistics = channel.get_statistics()

    assert statistics["attempted_deliveries"] == 2

    assert statistics["successful_deliveries"] == 0

    assert statistics["failed_deliveries"] == 2

    assert statistics["delivery_rate"] == 0.0


def test_recipient_statistics():

    channel = CommunicationChannel()

    message = channel.publish_position(
        "x500_1",
        position()
    )

    channel.deliver(message, "x500_0")

    channel.deliver(message, "x500_2")

    statistics = channel.get_recipient_statistics()

    assert statistics["x500_0"][
        "attempted_deliveries"
    ] == 1

    assert statistics["x500_2"][
        "delivery_rate"
    ] == 1.0


def test_recipient_loss_statistics():

    channel = CommunicationChannel(
        CommunicationDisturbance(
            mode="random_loss",
            loss_probability=1.0
        )
    )

    message = channel.publish_position(
        "x500_1",
        position()
    )

    channel.deliver(message, "x500_0")

    statistics = channel.get_recipient_statistics()

    assert statistics["x500_0"][
        "failed_deliveries"
    ] == 1

    assert statistics["x500_0"][
        "delivery_rate"
    ] == 0.0


def test_channel_interruption(monkeypatch):

    clock = [100.0]

    monkeypatch.setattr(
        "simulation.communication.channel.time.monotonic",
        lambda: clock[0]
    )

    channel = CommunicationChannel(
        CommunicationDisturbance(
            mode="interruption",
            start_seconds=5,
            end_seconds=10
        )
    )

    clock[0] = 107.0

    message = channel.publish_position(
        "x500_1",
        position()
    )

    assert channel.deliver(
        message,
        "x500_0"
    ) is None

    clock[0] = 111.0

    message = channel.publish_position(
        "x500_1",
        position()
    )

    assert channel.deliver(
        message,
        "x500_0"
    ) is not None


def test_channel_reset_reproducibility():

    channel = CommunicationChannel(
        CommunicationDisturbance(
            mode="random_loss",
            loss_probability=0.5,
            seed=42
        )
    )

    def generate():

        decisions = []

        for _ in range(50):

            message = channel.publish_position(
                "x500_1",
                position()
            )

            decisions.append(
                channel.deliver(
                    message,
                    "x500_0"
                ) is not None
            )

        return decisions

    first = generate()

    channel.reset()

    second = generate()

    assert first == second

    assert channel.sequence == 50

    assert len(channel.history) == 50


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
                "x": index * 5,
                "y": 0,
                "z": 0
            }
        }

    gazebo = MagicMock()

    gazebo.get_model_position.side_effect = (
        lambda name: {
            "x": int(name.split("_")[-1]) * 5,
            "y": 5,
            "z": 5
        }
    )

    return CooperativeController(
        connections,
        controllers,
        baselines,
        gazebo
    )


def test_missing_message_does_not_issue_command(
    cooperative
):

    cooperative.channel = CommunicationChannel(
        CommunicationDisturbance(
            mode="random_loss",
            loss_probability=1.0
        )
    )

    message = cooperative.channel.publish_position(
        "x500_1",
        position()
    )

    result = asyncio.run(
        cooperative.update_follower(
            "x500_0",
            message
        )
    )

    assert result["message_received"] is False

    assert result["command_attempted"] is False

    assert result["command_success"] is None

    assert result["status"] == "message_unavailable"

    cooperative.controllers[
        "x500_0"
    ].set_position_target.assert_not_awaited()


def test_delivered_message_issues_command(
    cooperative
):

    message = cooperative.channel.publish_position(
        "x500_1",
        position(5, 5, -5)
    )

    result = asyncio.run(
        cooperative.update_follower(
            "x500_0",
            message
        )
    )

    assert result["message_received"] is True

    assert result["command_attempted"] is True

    assert result["command_success"] is True

    assert result["status"] == "target_updated"


def test_command_failure_distinguished_from_loss(
    cooperative
):

    cooperative.controllers[
        "x500_0"
    ].set_position_target.return_value = {
        "success": False
    }

    message = cooperative.channel.publish_position(
        "x500_1",
        position()
    )

    result = asyncio.run(
        cooperative.update_follower(
            "x500_0",
            message
        )
    )

    assert result["message_received"] is True

    assert result["command_attempted"] is True

    assert result["command_success"] is False

    assert result["status"] == "command_failed"


def test_disturbed_step_preserves_measurements(
    cooperative
):

    cooperative.channel = CommunicationChannel(
        CommunicationDisturbance(
            mode="random_loss",
            loss_probability=1.0
        )
    )

    result = asyncio.run(
        cooperative.step()
    )

    assert result["communication"][
        "failed_deliveries"
    ] == 2

    assert result["communication"][
        "delivery_rate"
    ] == 0.0

    assert len(result["gazebo_positions"]) == 3

    assert "formation" in result

    assert len(cooperative.samples) == 1
