
import math

import pytest

from simulation.defenses.base import CommunicationDefense
from simulation.defenses.no_defense import NoDefense
from simulation.defenses.predictive import PredictiveDefense
from simulation.defenses.registry import DefenseRegistry


def position(north=0.0, east=0.0, down=-5.0):

    return {
        "north_m": north,
        "east_m": east,
        "down_m": down
    }


def message(
    sequence=1,
    timestamp=1.0,
    north=1.0,
    east=0.0,
    down=-5.0,
    recipient="x500_0",
    sender="x500_1"
):

    return {
        "sender": sender,
        "recipient": recipient,
        "sequence": sequence,
        "timestamp": timestamp,
        "position": position(north, east, down)
    }


def prepare_defense(**configuration):

    defense = PredictiveDefense(
        **configuration
    )

    defense.resolve(
        "x500_0",
        message(1, 1.0, 1.0),
        1.0
    )

    defense.resolve(
        "x500_0",
        message(2, 2.0, 2.0),
        2.0
    )

    return defense


# ----------------------------------------
# Common defense interface
# ----------------------------------------


def test_base_defense_is_abstract():

    with pytest.raises(TypeError):

        CommunicationDefense()


def test_no_defense_implements_interface():

    assert isinstance(
        NoDefense(),
        CommunicationDefense
    )


def test_predictive_defense_implements_interface():

    assert isinstance(
        PredictiveDefense(),
        CommunicationDefense
    )


# ----------------------------------------
# Undefended baseline
# ----------------------------------------


def test_no_defense_uses_received_position():

    defense = NoDefense()

    result = defense.resolve(
        "x500_0",
        message(),
        1.0
    )

    assert result["status"] == "received"
    assert result["position"] == position(1.0)
    assert result["source_sequences"] == [1]


def test_no_defense_holds_when_message_missing():

    defense = NoDefense()

    result = defense.resolve(
        "x500_0",
        None,
        2.0
    )

    assert result["status"] == "hold"
    assert result["position"] is None


def test_no_defense_configuration():

    assert NoDefense().get_configuration() == {
        "name": "none"
    }


def test_no_defense_reset():

    defense = NoDefense()

    defense.reset()

    assert defense.get_configuration()["name"] == "none"


# ----------------------------------------
# Predictive defense behavior
# ----------------------------------------


def test_predictive_defense_uses_fresh_message():

    defense = PredictiveDefense()

    result = defense.resolve(
        "x500_0",
        message(),
        1.0
    )

    assert result["status"] == "received"
    assert result["position"] == position(1.0)


def test_predictive_defense_without_history():

    defense = PredictiveDefense()

    result = defense.resolve(
        "x500_0",
        None,
        1.0
    )

    assert result["status"] == "hold"
    assert result["reason"] == "insufficient_history"


def test_predictive_defense_with_one_observation():

    defense = PredictiveDefense()

    defense.resolve(
        "x500_0",
        message(),
        1.0
    )

    result = defense.resolve(
        "x500_0",
        None,
        2.0
    )

    assert result["status"] == "hold"
    assert result["reason"] == "insufficient_history"


def test_predictive_defense_estimates_position():

    defense = prepare_defense()

    result = defense.resolve(
        "x500_0",
        None,
        3.0
    )

    assert result["status"] == "predicted"
    assert result["position"]["north_m"] == pytest.approx(3.0)
    assert result["source_sequences"] == [1, 2]


def test_predictive_defense_multiple_missing_messages():

    defense = prepare_defense()

    first = defense.resolve(
        "x500_0",
        None,
        3.0
    )

    second = defense.resolve(
        "x500_0",
        None,
        4.0
    )

    assert first["position"]["north_m"] == pytest.approx(3.0)
    assert second["position"]["north_m"] == pytest.approx(4.0)


def test_predictive_defense_supports_three_dimensions():

    defense = PredictiveDefense()

    defense.resolve(
        "x500_0",
        message(1, 1.0, 1.0, 1.0, -5.0),
        1.0
    )

    defense.resolve(
        "x500_0",
        message(2, 2.0, 2.0, 2.0, -6.0),
        2.0
    )

    result = defense.resolve(
        "x500_0",
        None,
        3.0
    )

    assert result["position"] == pytest.approx(
        position(3.0, 3.0, -7.0)
    )


def test_predictive_defense_stationary_leader():

    defense = PredictiveDefense()

    defense.resolve(
        "x500_0",
        message(1, 1.0, 2.0),
        1.0
    )

    defense.resolve(
        "x500_0",
        message(2, 2.0, 2.0),
        2.0
    )

    result = defense.resolve(
        "x500_0",
        None,
        3.0
    )

    assert result["position"]["north_m"] == pytest.approx(2.0)


def test_predictive_defense_at_horizon():

    defense = prepare_defense(
        max_prediction_seconds=3.0
    )

    result = defense.resolve(
        "x500_0",
        None,
        5.0
    )

    assert result["status"] == "predicted"


def test_predictive_defense_beyond_horizon():

    defense = prepare_defense(
        max_prediction_seconds=3.0
    )

    result = defense.resolve(
        "x500_0",
        None,
        5.1
    )

    assert result["status"] == "hold"
    assert result["reason"] == "prediction_horizon_exceeded"
    assert result["position"] is None


def test_predictive_defense_limits_velocity():

    defense = PredictiveDefense(
        max_speed_m_s=3.0
    )

    defense.resolve(
        "x500_0",
        message(1, 1.0, 0.0),
        1.0
    )

    defense.resolve(
        "x500_0",
        message(2, 2.0, 10.0),
        2.0
    )

    result = defense.resolve(
        "x500_0",
        None,
        3.0
    )

    assert result["position"]["north_m"] == pytest.approx(13.0)


def test_predictive_defense_limits_vector_speed():

    defense = PredictiveDefense(
        max_speed_m_s=2.0
    )

    defense.resolve(
        "x500_0",
        message(1, 1.0, 0.0, 0.0),
        1.0
    )

    defense.resolve(
        "x500_0",
        message(2, 2.0, 10.0, 10.0),
        2.0
    )

    result = defense.resolve(
        "x500_0",
        None,
        3.0
    )

    displacement = math.hypot(
        result["position"]["north_m"] - 10.0,
        result["position"]["east_m"] - 10.0
    )

    assert displacement == pytest.approx(2.0)


def test_predictive_defense_rejects_large_observation_gap():

    defense = PredictiveDefense(
        max_observation_gap_seconds=2.0
    )

    defense.resolve(
        "x500_0",
        message(1, 1.0, 1.0),
        1.0
    )

    defense.resolve(
        "x500_0",
        message(2, 4.0, 4.0),
        4.0
    )

    result = defense.resolve(
        "x500_0",
        None,
        5.0
    )

    assert result["status"] == "hold"
    assert result["reason"] == "invalid_observation_interval"


def test_predictive_defense_prioritizes_restored_communication():

    defense = prepare_defense()

    defense.resolve(
        "x500_0",
        None,
        3.0
    )

    result = defense.resolve(
        "x500_0",
        message(4, 4.0, 2.5),
        4.0
    )

    assert result["status"] == "received"
    assert result["position"]["north_m"] == pytest.approx(2.5)


# ----------------------------------------
# Information isolation and reproducibility
# ----------------------------------------


def test_predictive_defense_isolates_recipients():

    defense = prepare_defense()

    result = defense.resolve(
        "x500_2",
        None,
        3.0
    )

    assert result["status"] == "hold"
    assert result["reason"] == "insufficient_history"


def test_predictions_do_not_modify_history():

    defense = prepare_defense()

    defense.resolve(
        "x500_0",
        None,
        3.0
    )

    defense.resolve(
        "x500_0",
        None,
        4.0
    )

    history = defense.get_history(
        "x500_0"
    )

    assert len(history) == 2

    assert [
        observation["sequence"]
        for observation in history
    ] == [1, 2]


def test_predictive_defense_keeps_latest_two_observations():

    defense = prepare_defense()

    defense.resolve(
        "x500_0",
        message(3, 3.0, 3.0),
        3.0
    )

    assert [
        observation["sequence"]
        for observation in defense.get_history("x500_0")
    ] == [2, 3]


def test_predictive_defense_reset_clears_history():

    defense = prepare_defense()

    defense.reset()

    result = defense.resolve(
        "x500_0",
        None,
        3.0
    )

    assert result["status"] == "hold"
    assert result["reason"] == "insufficient_history"


def test_predictive_defense_is_deterministic():

    first = prepare_defense()

    second = prepare_defense()

    assert first.resolve(
        "x500_0",
        None,
        3.0
    ) == second.resolve(
        "x500_0",
        None,
        3.0
    )


def test_predictive_defense_copies_received_position():

    defense = PredictiveDefense()

    received = message()

    result = defense.resolve(
        "x500_0",
        received,
        1.0
    )

    received["position"]["north_m"] = 999.0

    assert result["position"]["north_m"] == 1.0

    assert defense.get_history(
        "x500_0"
    )[-1]["position"]["north_m"] == 1.0


def test_predictive_defense_rejects_duplicate_message():

    defense = prepare_defense()

    result = defense.resolve(
        "x500_0",
        message(2, 2.0, 2.0),
        2.1
    )

    assert result["status"] == "hold"


def test_predictive_defense_rejects_out_of_order_message():

    defense = prepare_defense()

    result = defense.resolve(
        "x500_0",
        message(1, 1.0, 1.0),
        2.1
    )

    assert result["status"] == "hold"


def test_predictive_defense_rejects_unexpected_sender():

    defense = prepare_defense()

    result = defense.resolve(
        "x500_0",
        message(
            3,
            3.0,
            3.0,
            sender="unexpected"
        ),
        3.0
    )

    assert result["status"] == "hold"


def test_predictive_defense_rejects_stale_message():

    defense = PredictiveDefense()

    result = defense.resolve(
        "x500_0",
        message(),
        10.0
    )

    assert result["status"] == "hold"
    assert result["reason"] == "stale_message"


def test_predictive_defense_reports_configuration():

    defense = PredictiveDefense(
        max_prediction_seconds=2.0,
        max_speed_m_s=4.0,
        max_observation_gap_seconds=5.0
    )

    assert defense.get_configuration() == {
        "name": "predictive",
        "max_prediction_seconds": 2.0,
        "max_speed_m_s": 4.0,
        "max_observation_gap_seconds": 5.0
    }


# ----------------------------------------
# Input validation
# ----------------------------------------


@pytest.mark.parametrize(
    "parameter",
    [
        "max_prediction_seconds",
        "max_speed_m_s",
        "max_observation_gap_seconds"
    ]
)
@pytest.mark.parametrize(
    "value",
    [
        0,
        -1,
        True,
        "invalid",
        float("inf"),
        float("nan")
    ]
)
def test_predictive_defense_rejects_invalid_parameters(
    parameter,
    value
):

    with pytest.raises(ValueError):

        PredictiveDefense(
            **{parameter: value}
        )


def test_defense_rejects_invalid_recipient():

    with pytest.raises(ValueError):

        NoDefense().resolve(
            "",
            None,
            1.0
        )


def test_defense_rejects_invalid_time():

    with pytest.raises(ValueError):

        NoDefense().resolve(
            "x500_0",
            None,
            -1.0
        )


def test_defense_rejects_future_message():

    with pytest.raises(ValueError):

        PredictiveDefense().resolve(
            "x500_0",
            message(timestamp=5.0),
            1.0
        )


def test_defense_rejects_wrong_recipient():

    with pytest.raises(ValueError):

        PredictiveDefense().resolve(
            "x500_2",
            message(recipient="x500_0"),
            1.0
        )


def test_defense_rejects_invalid_sequence():

    with pytest.raises(ValueError):

        PredictiveDefense().resolve(
            "x500_0",
            message(sequence=0),
            1.0
        )


def test_defense_rejects_invalid_position():

    received = message()

    received["position"]["north_m"] = float("nan")

    with pytest.raises(ValueError):

        PredictiveDefense().resolve(
            "x500_0",
            received,
            1.0
        )


# ----------------------------------------
# Defense registry
# ----------------------------------------


def test_registry_lists_supported_defenses():

    registry = DefenseRegistry()

    assert registry.list_defenses() == [
        "none",
        "predictive"
    ]


def test_registry_creates_default_defense():

    registry = DefenseRegistry()

    assert isinstance(
        registry.create(),
        NoDefense
    )


def test_registry_creates_predictive_defense():

    registry = DefenseRegistry()

    defense = registry.create({
        "name": "predictive"
    })

    assert isinstance(
        defense,
        PredictiveDefense
    )


def test_registry_passes_configuration():

    registry = DefenseRegistry()

    defense = registry.create({
        "name": "predictive",
        "max_prediction_seconds": 1.5
    })

    assert defense.max_prediction_seconds == 1.5


def test_registry_rejects_unknown_defense():

    registry = DefenseRegistry()

    with pytest.raises(ValueError):

        registry.create({
            "name": "unknown"
        })


def test_registry_rejects_unknown_parameter():

    registry = DefenseRegistry()

    with pytest.raises(ValueError):

        registry.create({
            "name": "predictive",
            "unknown_parameter": 1
        })


def test_registry_rejects_invalid_configuration():

    registry = DefenseRegistry()

    with pytest.raises(ValueError):

        registry.create("predictive")


def test_registry_rejects_duplicate_registration():

    registry = DefenseRegistry()

    with pytest.raises(ValueError):

        registry.register(NoDefense)


def test_registry_rejects_invalid_defense_class():

    registry = DefenseRegistry()

    with pytest.raises(ValueError):

        registry.register(dict)


def test_registry_creates_independent_instances():

    registry = DefenseRegistry()

    first = registry.create({
        "name": "predictive"
    })

    second = registry.create({
        "name": "predictive"
    })

    assert first is not second

    first.resolve(
        "x500_0",
        message(),
        1.0
    )

    assert second.histories == {}


def test_registry_preserves_input_configuration():

    registry = DefenseRegistry()

    configuration = {
        "name": "predictive",
        "max_prediction_seconds": 2.0
    }

    original = configuration.copy()

    registry.create(configuration)

    assert configuration == original


def test_registry_describes_capabilities():

    registry = DefenseRegistry()

    capabilities = registry.describe()

    assert capabilities["none"]["name"] == "none"

    assert capabilities["predictive"][
        "default_configuration"
    ]["max_prediction_seconds"] == 3.0
