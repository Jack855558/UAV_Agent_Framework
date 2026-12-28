
import pytest

from simulation.communication.channel import (
    CommunicationChannel
)

from simulation.communication.disturbance import (
    CommunicationDisturbance
)

from verification.experiment_verifier import (
    ExperimentVerifier
)

from verification.recovery_metrics import (
    RecoveryMetrics
)

from experiments.run_cooperative_mission import (
    build_configuration
)


RECIPIENTS = ["x500_0", "x500_2"]


def generate_history(
    mode="healthy",
    probability=0.0,
    seed=42
):

    channel = CommunicationChannel(
        CommunicationDisturbance(
            mode=mode,
            loss_probability=probability,
            seed=seed
        )
    )

    for index in range(20):

        message = channel.publish_position(
            "x500_1",
            {
                "north_m": float(index),
                "east_m": 5.0,
                "down_m": -5.0
            }
        )

        for recipient in RECIPIENTS:

            channel.deliver(
                message,
                recipient
            )

    return channel


def verify_channel(channel):

    return ExperimentVerifier.verify_communication(
        configuration=channel.get_configuration(),
        history=channel.history,
        expected_recipients=RECIPIENTS,
        published_messages=channel.sequence
    )


def test_healthy_communication_verified():

    channel = generate_history()

    result = verify_channel(channel)

    assert result["success"]

    assert result["delivery_rate"] == 1.0


def test_random_loss_verified():

    channel = generate_history(
        mode="random_loss",
        probability=0.3
    )

    result = verify_channel(channel)

    assert result["success"]

    assert result["failed_deliveries"] > 0


def test_complete_loss_is_valid_disturbance():

    channel = generate_history(
        mode="random_loss",
        probability=1.0
    )

    result = verify_channel(channel)

    assert result["success"]

    assert result["delivery_rate"] == 0.0


def test_incorrect_delivery_detected():

    channel = generate_history()

    channel.history[0]["delivered"] = False

    result = verify_channel(channel)

    assert not result["success"]

    assert not result["checks"][
        "delivery_decisions_correct"
    ]


def test_missing_delivery_record():

    channel = generate_history()

    channel.history.pop()

    result = verify_channel(channel)

    assert not result["success"]

    assert not result["checks"][
        "delivery_records_complete"
    ]


def test_duplicate_delivery_record():

    channel = generate_history()

    channel.history.append(
        channel.history[0].copy()
    )

    result = verify_channel(channel)

    assert not result["success"]


def test_incorrect_recipient():

    channel = generate_history()

    channel.history[0]["recipient"] = (
        "unknown_vehicle"
    )

    result = verify_channel(channel)

    assert not result["success"]


def test_incorrect_disturbance_mode():

    channel = generate_history()

    channel.history[0]["disturbance_mode"] = (
        "random_loss"
    )

    result = verify_channel(channel)

    assert not result["success"]


def test_empty_history_invalid():

    channel = CommunicationChannel()

    result = verify_channel(channel)

    assert not result["success"]


def test_interruption_verification(monkeypatch):

    clock = [100.0]

    monkeypatch.setattr(
        "simulation.communication.channel.time.monotonic",
        lambda: clock[0]
    )

    channel = CommunicationChannel(
        CommunicationDisturbance(
            mode="interruption",
            start_seconds=2.0,
            end_seconds=5.0
        )
    )

    for elapsed in (0, 2, 3, 5, 6):

        clock[0] = 100 + elapsed

        message = channel.publish_position(
            "x500_1",
            {
                "north_m": 0,
                "east_m": 0,
                "down_m": 0
            }
        )

        for recipient in RECIPIENTS:

            channel.deliver(
                message,
                recipient
            )

    result = verify_channel(channel)

    assert result["success"]

    assert result["failed_deliveries"] == 4

    assert result["successful_deliveries"] == 6


def test_interruption_without_recovery_observation(
    monkeypatch
):

    clock = [100.0]

    monkeypatch.setattr(
        "simulation.communication.channel.time.monotonic",
        lambda: clock[0]
    )

    channel = CommunicationChannel(
        CommunicationDisturbance(
            mode="interruption",
            start_seconds=0,
            end_seconds=5
        )
    )

    message = channel.publish_position(
        "x500_1",
        {
            "north_m": 0,
            "east_m": 0,
            "down_m": 0
        }
    )

    for recipient in RECIPIENTS:

        channel.deliver(
            message,
            recipient
        )

    result = verify_channel(channel)

    assert not result["success"]

    assert not result["checks"][
        "post_interruption_observed"
    ]


def test_valid_experiment_execution():

    result = ExperimentVerifier.verify_execution(
        control={
            "completed": True,
            "sample_count": 20
        },
        communication_verification={
            "success": True
        },
        command_failures=0
    )

    assert result["success"]


def test_unexpected_command_failure_invalidates_execution():

    result = ExperimentVerifier.verify_execution(
        control={
            "completed": True,
            "sample_count": 20
        },
        communication_verification={
            "success": True
        },
        command_failures=1
    )

    assert not result["success"]


def test_insufficient_measurements():

    result = ExperimentVerifier.verify_execution(
        control={
            "completed": True,
            "sample_count": 1
        },
        communication_verification={
            "success": True
        },
        command_failures=0
    )

    assert not result["success"]


def test_incomplete_control_execution():

    result = ExperimentVerifier.verify_execution(
        control={
            "completed": False,
            "sample_count": 20
        },
        communication_verification={
            "success": True
        },
        command_failures=0
    )

    assert not result["success"]


def sample(elapsed, accurate):

    return {
        "elapsed_seconds": elapsed,
        "formation": {
            "checks": {
                "formation_accuracy": accurate
            }
        }
    }


def test_recovery_time():

    samples = [
        sample(1, True),
        sample(3, False),
        sample(5, False),
        sample(7, True),
        sample(8, True),
        sample(9, True)
    ]

    result = RecoveryMetrics.calculate(
        samples,
        disturbance_end_seconds=5
    )

    assert result["recovered"]

    assert result["recovery_time_seconds"] == 2


def test_temporary_recovery_not_counted():

    samples = [
        sample(5, True),
        sample(6, False),
        sample(7, True),
        sample(8, True)
    ]

    result = RecoveryMetrics.calculate(
        samples,
        disturbance_end_seconds=5
    )

    assert result["recovery_time_seconds"] == 2


def test_no_recovery():

    samples = [
        sample(5, False),
        sample(6, False),
        sample(7, False)
    ]

    result = RecoveryMetrics.calculate(
        samples,
        disturbance_end_seconds=5
    )

    assert not result["recovered"]

    assert result["recovery_time_seconds"] is None


def test_single_final_sample_not_sufficient():

    samples = [
        sample(5, False),
        sample(6, True)
    ]

    result = RecoveryMetrics.calculate(
        samples,
        disturbance_end_seconds=5
    )

    assert not result["recovered"]


def test_empty_recovery_samples():

    result = RecoveryMetrics.calculate([])

    assert not result["recovered"]


def test_healthy_settling_time():

    samples = [
        sample(1, False),
        sample(2, False),
        sample(3, True),
        sample(4, True)
    ]

    result = RecoveryMetrics.calculate(samples)

    assert result["recovery_time_seconds"] == 3


def test_healthy_configuration():

    configuration = build_configuration()

    assert configuration[
        "communication_condition"
    ] == "healthy"

    assert configuration["disturbance"][
        "loss_probability"
    ] == 0.0


def test_random_loss_configuration():

    configuration = build_configuration(
        mode="random_loss",
        loss_probability=0.3,
        seed=123
    )

    assert configuration["disturbance"][
        "loss_probability"
    ] == 0.3

    assert configuration["disturbance"][
        "seed"
    ] == 123


def test_interruption_configuration():

    configuration = build_configuration(
        mode="interruption",
        start_seconds=0,
        end_seconds=5
    )

    assert configuration["disturbance"][
        "mode"
    ] == "interruption"

    assert configuration["disturbance"][
        "end_seconds"
    ] == 5


def test_interruption_exceeds_mission_duration():

    with pytest.raises(ValueError):

        build_configuration(
            mode="interruption",
            start_seconds=0,
            end_seconds=40
        )


def test_equivalent_mission_parameters():

    healthy = build_configuration()

    disturbed = build_configuration(
        mode="random_loss"
    )

    for key in (
        "vehicle_count",
        "spacing_m",
        "target_altitude_m",
        "north_offset_m",
        "east_offset_m",
        "cooperative_duration_seconds",
        "formation_tolerance_m",
        "minimum_separation_m"
    ):

        assert healthy[key] == disturbed[key]
