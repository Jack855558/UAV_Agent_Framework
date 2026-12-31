import asyncio
import time

from unittest.mock import AsyncMock, Mock

import pytest

from experiments.run_cooperative_mission import (
    build_configuration
)

from simulation.communication.channel import (
    CommunicationChannel
)

from simulation.communication.disturbance import (
    CommunicationDisturbance
)

from simulation.defenses.registry import (
    DefenseRegistry
)

from simulation.flight.cooperative_controller import (
    CooperativeController
)

from verification.defense_metrics import (
    DefenseMetrics
)


RECIPIENT = "x500_0"


def position(north=0.0):

    return {
        "north_m": north,
        "east_m": 0.0,
        "down_m": -5.0
    }


def make_controller(defense="none"):

    controller = CooperativeController.__new__(
        CooperativeController
    )

    controller.channel = CommunicationChannel()

    controller.defense = DefenseRegistry().create({
        "name": defense
    })

    controller.defense_history = []

    controller.formation = Mock()

    controller.formation.calculate_follower_target.side_effect = (
        lambda recipient, estimate: estimate.copy()
    )

    flight_controller = Mock()

    flight_controller.set_position_target = AsyncMock(
        return_value={
            "success": True
        }
    )

    controller.controllers = {
        RECIPIENT: flight_controller
    }

    return controller


def prepare_prediction(controller):

    now = time.monotonic()

    for sequence, age, north in [
        (1, 2.0, 1.0),
        (2, 1.0, 2.0)
    ]:

        controller.defense.resolve(
            RECIPIENT,
            {
                "sender": "x500_1",
                "recipient": RECIPIENT,
                "sequence": sequence,
                "timestamp": now - age,
                "position": position(north)
            },
            now
        )

    controller.channel.sequence = 2


def enable_complete_loss(controller):

    controller.channel.disturbance = (
        CommunicationDisturbance(
            mode="random_loss",
            loss_probability=1.0
        )
    )


def update(controller, north=3.0):

    message = controller.channel.publish_position(
        "x500_1",
        position(north)
    )

    return asyncio.run(
        controller.update_follower(
            RECIPIENT,
            message
        )
    )


# ----------------------------------------
# Controller integration
# ----------------------------------------


def test_healthy_baseline_updates_target():

    controller = make_controller()

    result = update(controller)

    assert result["success"] is True

    assert result["message_received"] is True

    assert result["defense_decision"][
        "status"
    ] == "received"


def test_healthy_predictive_defense_uses_message():

    controller = make_controller("predictive")

    result = update(controller)

    assert result["success"] is True

    assert result["target"] == position(3.0)

    assert result["defense_decision"][
        "status"
    ] == "received"


def test_baseline_holds_during_message_loss():

    controller = make_controller()

    enable_complete_loss(controller)

    result = update(controller)

    assert result["status"] == "message_unavailable"

    assert result["command_attempted"] is False

    controller.controllers[
        RECIPIENT
    ].set_position_target.assert_not_awaited()


def test_predictive_defense_without_history_holds():

    controller = make_controller("predictive")

    enable_complete_loss(controller)

    result = update(controller)

    assert result["defense_decision"][
        "reason"
    ] == "insufficient_history"

    assert result["command_attempted"] is False


def test_predictive_defense_commands_during_loss():

    controller = make_controller("predictive")

    prepare_prediction(controller)

    enable_complete_loss(controller)

    result = update(controller)

    assert result["success"] is True

    assert result["message_received"] is False

    assert result["command_attempted"] is True

    assert result["defense_decision"][
        "status"
    ] == "predicted"

    controller.controllers[
        RECIPIENT
    ].set_position_target.assert_awaited_once()


def test_defense_does_not_receive_hidden_position():

    controller = make_controller("predictive")

    prepare_prediction(controller)

    enable_complete_loss(controller)

    result = update(
        controller,
        north=999.0
    )

    assert result["target"][
        "north_m"
    ] == pytest.approx(
        3.0,
        abs=0.2
    )

    assert controller.defense_history[-1][
        "received_message"
    ] is None


def test_defense_history_records_received_message():

    controller = make_controller("predictive")

    update(controller)

    record = controller.defense_history[-1]

    assert record["recipient"] == RECIPIENT

    assert record["message_received"] is True

    assert record["received_message"][
        "position"
    ] == position(3.0)


def test_defense_history_records_prediction_sources():

    controller = make_controller("predictive")

    prepare_prediction(controller)

    enable_complete_loss(controller)

    update(controller)

    assert controller.defense_history[-1][
        "decision"
    ]["source_sequences"] == [1, 2]


def test_prediction_does_not_change_delivery_statistics():

    controller = make_controller("predictive")

    prepare_prediction(controller)

    enable_complete_loss(controller)

    update(controller)

    statistics = controller.channel.get_statistics()

    assert statistics["successful_deliveries"] == 0

    assert statistics["failed_deliveries"] == 1

    assert statistics["delivery_rate"] == 0.0


def test_prediction_command_failure_is_reported():

    controller = make_controller("predictive")

    prepare_prediction(controller)

    enable_complete_loss(controller)

    controller.controllers[
        RECIPIENT
    ].set_position_target.return_value = {
        "success": False
    }

    result = update(controller)

    assert result["success"] is False

    assert result["status"] == "command_failed"

    assert result["command_success"] is False


def test_defense_uses_fresh_message_after_loss():

    controller = make_controller("predictive")

    prepare_prediction(controller)

    enable_complete_loss(controller)

    update(controller)

    controller.channel.disturbance = (
        CommunicationDisturbance()
    )

    result = update(
        controller,
        north=4.0
    )

    assert result["defense_decision"][
        "status"
    ] == "received"

    assert result["target"] == position(4.0)


# ----------------------------------------
# Defense metrics
# ----------------------------------------


def record(
    status,
    received,
    recipient=RECIPIENT,
    reason=None
):

    return {
        "recipient": recipient,
        "message_received": received,
        "decision": {
            "status": status,
            "reason": reason
        }
    }


def test_empty_defense_metrics():

    metrics = DefenseMetrics.summarize([])

    assert metrics["total_decisions"] == 0

    assert metrics["prediction_coverage"] is None


def test_healthy_defense_metrics():

    metrics = DefenseMetrics.summarize([
        record("received", True),
        record("received", True)
    ])

    assert metrics["received_decisions"] == 2

    assert metrics["missing_messages"] == 0

    assert metrics["prediction_coverage"] is None


def test_defense_metrics_counts_predictions():

    metrics = DefenseMetrics.summarize([
        record("received", True),
        record("predicted", False),
        record("predicted", False)
    ])

    assert metrics["prediction_decisions"] == 2

    assert metrics["predictions_during_loss"] == 2

    assert metrics["prediction_coverage"] == 1.0


def test_defense_metrics_calculates_coverage():

    metrics = DefenseMetrics.summarize([
        record("predicted", False),
        record("hold", False)
    ])

    assert metrics["prediction_coverage"] == 0.5

    assert metrics["holds_during_loss"] == 1


def test_defense_metrics_counts_fallback_reasons():

    metrics = DefenseMetrics.summarize([
        record(
            "hold",
            False,
            reason="insufficient_history"
        ),
        record(
            "hold",
            False,
            reason="insufficient_history"
        ),
        record(
            "hold",
            False,
            reason="prediction_horizon_exceeded"
        )
    ])

    assert metrics["fallback_reasons"] == {
        "insufficient_history": 2,
        "prediction_horizon_exceeded": 1
    }


def test_defense_metrics_separates_recipients():

    metrics = DefenseMetrics.summarize([
        record(
            "predicted",
            False,
            recipient="x500_0"
        ),
        record(
            "hold",
            False,
            recipient="x500_2"
        )
    ])

    assert metrics["recipients"]["x500_0"][
        "prediction_decisions"
    ] == 1

    assert metrics["recipients"]["x500_2"][
        "hold_decisions"
    ] == 1


def test_defense_metrics_rejects_unknown_status():

    with pytest.raises(ValueError):

        DefenseMetrics.summarize([
            record("unknown", False)
        ])


# ----------------------------------------
# Experiment configuration
# ----------------------------------------


def test_default_experiment_has_no_defense():

    configuration = build_configuration()

    assert configuration["defense"] == "none"

    assert configuration[
        "defense_configuration"
    ] == {
        "name": "none"
    }


def test_experiment_supports_predictive_defense():

    configuration = build_configuration(
        defense="predictive"
    )

    assert configuration["defense"] == "predictive"

    assert configuration[
        "defense_configuration"
    ]["name"] == "predictive"


def test_experiment_supports_defense_parameters():

    configuration = build_configuration(
        defense="predictive",
        max_prediction_seconds=2.0,
        max_speed_m_s=4.0,
        max_observation_gap_seconds=5.0
    )

    assert configuration[
        "defense_configuration"
    ] == {
        "name": "predictive",
        "max_prediction_seconds": 2.0,
        "max_speed_m_s": 4.0,
        "max_observation_gap_seconds": 5.0
    }


def test_experiment_rejects_unknown_defense():

    with pytest.raises(ValueError):

        build_configuration(
            defense="unknown"
        )


def test_experiment_rejects_invalid_prediction_horizon():

    with pytest.raises(ValueError):

        build_configuration(
            defense="predictive",
            max_prediction_seconds=-1.0
        )


def test_defended_and_undefended_missions_are_equivalent():

    baseline = build_configuration(
        mode="random_loss",
        loss_probability=0.3,
        seed=42,
        defense="none"
    )

    defended = build_configuration(
        mode="random_loss",
        loss_probability=0.3,
        seed=42,
        defense="predictive"
    )

    excluded = {
        "defense",
        "defense_configuration"
    }

    assert {
        key: value
        for key, value in baseline.items()
        if key not in excluded
    } == {
        key: value
        for key, value in defended.items()
        if key not in excluded
    }