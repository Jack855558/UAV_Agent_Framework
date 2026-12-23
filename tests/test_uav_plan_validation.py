
import pytest

from agent.planner import PlanValidator


def make_uav_plan(inputs):

    return {
        "actions": [
            {
                "tool": "create_uav_simulation",
                "inputs": inputs
            }
        ]
    }


def validate_uav_plan(inputs):

    validator = PlanValidator()

    validator.validate(
        make_uav_plan(inputs),
        ["create_uav_simulation"]
    )


def test_uav_plan_accepts_required_inputs():

    validate_uav_plan({
        "world_name": "security_lab"
    })


def test_uav_plan_accepts_optional_inputs():

    validate_uav_plan({
        "world_name": "security_lab",
        "headless": False,
        "readiness_timeout": 60
    })


def test_uav_plan_rejects_missing_world_name():

    with pytest.raises(ValueError):

        validate_uav_plan({})


def test_uav_plan_rejects_invalid_world_names():

    invalid_names = [
        "",
        " ",
        "security lab",
        "../security_lab",
        "security-lab",
        123,
        None
    ]

    for name in invalid_names:

        with pytest.raises(ValueError):

            validate_uav_plan({
                "world_name": name
            })


def test_uav_plan_accepts_valid_world_names():

    for name in [
        "security_lab",
        "world123",
        "UAV_Test_01"
    ]:

        validate_uav_plan({
            "world_name": name
        })


def test_uav_plan_rejects_invalid_headless():

    for value in ["true", 1, 0, None]:

        with pytest.raises(ValueError):

            validate_uav_plan({
                "world_name": "security_lab",
                "headless": value
            })


def test_uav_plan_accepts_valid_headless():

    for value in [True, False]:

        validate_uav_plan({
            "world_name": "security_lab",
            "headless": value
        })


def test_uav_plan_rejects_invalid_timeouts():

    invalid_timeouts = [
        0,
        -1,
        121,
        True,
        False,
        "30",
        None,
        float("inf"),
        float("nan")
    ]

    for value in invalid_timeouts:

        with pytest.raises(ValueError):

            validate_uav_plan({
                "world_name": "security_lab",
                "readiness_timeout": value
            })


def test_uav_plan_accepts_valid_timeouts():

    for value in [0.5, 1, 30, 120]:

        validate_uav_plan({
            "world_name": "security_lab",
            "readiness_timeout": value
        })


def test_uav_plan_rejects_unsupported_inputs():

    with pytest.raises(ValueError):

        validate_uav_plan({
            "world_name": "security_lab",
            "vehicle_count": 5
        })


def test_uav_plan_rejects_unavailable_tool():

    validator = PlanValidator()

    with pytest.raises(ValueError):

        validator.validate(
            make_uav_plan({
                "world_name": "security_lab"
            }),
            ["create_gazebo_world"]
        )


def test_uav_plan_validation_preserves_inputs():

    validator = PlanValidator()

    plan = make_uav_plan({
        "world_name": "security_lab"
    })

    validator.validate(
        plan,
        ["create_uav_simulation"]
    )

    assert plan["actions"][0]["inputs"] == {
        "world_name": "security_lab"
    }


def test_uav_headless_error_explains_json_boolean():

    with pytest.raises(ValueError) as error:

        validate_uav_plan({
            "world_name": "repair_lab",
            "headless": "false"
        })

    message = str(error.value)

    assert "Headless must be a boolean." in message

    assert "without quotation marks" in message


def test_uav_headless_error_contains_valid_example():

    with pytest.raises(ValueError) as error:

        validate_uav_plan({
            "world_name": "repair_lab",
            "headless": "false"
        })

    assert '"headless": false is valid' in str(
        error.value
    )


def test_uav_headless_error_contains_invalid_example():

    with pytest.raises(ValueError) as error:

        validate_uav_plan({
            "world_name": "repair_lab",
            "headless": "false"
        })

    assert '"headless": "false" is invalid' in str(
        error.value
    )
