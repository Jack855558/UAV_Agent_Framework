
import json
import pytest

from unittest.mock import MagicMock

from agent.requirements import TaskRequirementExtractor
from verification.task_verifier import TaskVerifier
from agent.loop import AgentLoop


def make_plan(**kwargs):

    return {
        "actions": [
            {
                "tool": "create_uav_simulation",
                "inputs": {
                    "world_name": "conversion_lab",
                    **kwargs
                }
            }
        ]
    }


@pytest.mark.parametrize(
    "task,expected",
    [
        ("Create one UAV.", 1),
        ("Create two drones.", 2),
        ("Create three UAVs.", 3),
        ("Create 3 X500 UAVs.", 3),
        ("Deploy four drones.", 4)
    ]
)
def test_extract_vehicle_count(task, expected):

    extractor = TaskRequirementExtractor()

    assert (
        extractor.extract_vehicle_count(task)
        == expected
    )


@pytest.mark.parametrize(
    "task,expected",
    [
        ("Ten feet apart", 3.048),
        ("Twenty feet apart", 6.096),
        ("20 ft apart", 6.096),
        ("Five metres apart", 5.0),
        ("Separated by 3 meters", 3.0),
        ("Spacing of 4 m", 4.0),
        ("2.5 metres apart", 2.5),
        ("Twenty-five feet apart", 7.62)
    ]
)
def test_extract_spacing(task, expected):

    extractor = TaskRequirementExtractor()

    assert extractor.extract_spacing(
        task
    ) == pytest.approx(expected)


@pytest.mark.parametrize(
    "task,expected",
    [
        ("Use a graphical interface", False),
        ("Use a GUI", False),
        ("Run headless", True),
        ("Without a graphical interface", True),
        ("No GUI", True)
    ]
)
def test_extract_headless(task, expected):

    extractor = TaskRequirementExtractor()

    assert extractor.extract_headless(task) is expected


def test_extract_world_name():

    extractor = TaskRequirementExtractor()

    assert extractor.extract_world_name(
        "Create a world called conversion_lab."
    ) == "conversion_lab"


def test_extract_complete_requirements():

    extractor = TaskRequirementExtractor()

    requirements = extractor.extract(
        "Deploy three drones twenty feet apart "
        "in a graphical world called conversion_lab."
    )

    assert requirements == {
        "vehicle_count": 3,
        "spacing_m": 6.096,
        "world_name": "conversion_lab",
        "headless": False
    }


def test_unspecified_requirements_not_invented():

    extractor = TaskRequirementExtractor()

    assert extractor.extract(
        "Create a simulation."
    ) == {}


def test_conflicting_vehicle_counts():

    extractor = TaskRequirementExtractor()

    with pytest.raises(
        ValueError,
        match="Conflicting vehicle count"
    ):

        extractor.extract(
            "Create two UAVs and three drones."
        )


def test_conflicting_spacing():

    extractor = TaskRequirementExtractor()

    with pytest.raises(
        ValueError,
        match="Conflicting spacing"
    ):

        extractor.extract(
            "Create three UAVs five metres apart "
            "with spacing of 10 metres."
        )


def test_correct_plan_accepted():

    verifier = TaskVerifier()

    result = verifier.verify(
        "Create three UAVs twenty feet apart "
        "in a graphical world called conversion_lab.",
        make_plan(
            vehicle_count=3,
            spacing_m=6.096,
            headless=False
        )
    )

    assert result["success"]
    assert result["failed_checks"] == []


def test_original_conversion_failure_detected():

    verifier = TaskVerifier()

    result = verifier.verify(
        "Create three UAVs twenty feet apart.",
        make_plan(
            vehicle_count=3,
            spacing_m=20.0
        )
    )

    assert not result["success"]

    assert result["failed_checks"] == [
        "spacing_m"
    ]

    assert (
        result["checks"]["spacing_m"]["expected"]
        == 6.096
    )


def test_wrong_vehicle_count_detected():

    verifier = TaskVerifier()

    result = verifier.verify(
        "Create three UAVs.",
        make_plan(vehicle_count=2)
    )

    assert not result["success"]
    assert "vehicle_count" in result["failed_checks"]


def test_missing_vehicle_count_detected():

    verifier = TaskVerifier()

    result = verifier.verify(
        "Create three UAVs.",
        make_plan()
    )

    assert not result["success"]


def test_wrong_world_detected():

    verifier = TaskVerifier()

    result = verifier.verify(
        "Create a world called different_lab.",
        make_plan()
    )

    assert not result["success"]
    assert "world_name" in result["failed_checks"]


def test_wrong_graphical_preference_detected():

    verifier = TaskVerifier()

    result = verifier.verify(
        "Create a graphical simulation.",
        make_plan(headless=True)
    )

    assert not result["success"]
    assert "headless" in result["failed_checks"]


def test_unsupported_vehicle_count_rejected():

    verifier = TaskVerifier()

    with pytest.raises(
        ValueError,
        match="Requested vehicle count"
    ):

        verifier.verify(
            "Create four UAVs.",
            make_plan(vehicle_count=3)
        )


def test_unsupported_spacing_rejected():

    verifier = TaskVerifier()

    with pytest.raises(
        ValueError,
        match="Requested spacing"
    ):

        verifier.verify(
            "Create three UAVs 25 metres apart.",
            make_plan(vehicle_count=3)
        )


def test_single_vehicle_spacing_rejected():

    verifier = TaskVerifier()

    with pytest.raises(
        ValueError,
        match="Spacing requires"
    ):

        verifier.verify(
            "Create one UAV five metres apart.",
            make_plan()
        )


def test_spacing_without_multiple_vehicles_fails():

    verifier = TaskVerifier()

    result = verifier.verify(
        "Deploy UAVs three metres apart.",
        make_plan()
    )

    assert not result["success"]
    assert "spacing_m" in result["failed_checks"]


def test_validation_error_contains_expected_value():

    verifier = TaskVerifier()

    with pytest.raises(
        ValueError,
        match="expected 6.096"
    ):

        verifier.validate(
            "Create three UAVs twenty feet apart.",
            make_plan(
                vehicle_count=3,
                spacing_m=20.0
            )
        )


def test_agent_repairs_unit_conversion():

    adapter = MagicMock()

    adapter.generate.side_effect = [
        json.dumps(
            make_plan(
                vehicle_count=3,
                spacing_m=20.0
            )
        ),
        json.dumps(
            make_plan(
                vehicle_count=3,
                spacing_m=6.096
            )
        )
    ]

    agent = AgentLoop(
        simulation_mode="uav",
        llm_adapter=adapter,
        max_plan_repairs=1
    )

    plan = agent.plan(
        "Create three UAVs twenty feet apart."
    )

    assert (
        plan["actions"][0]["inputs"]["spacing_m"]
        == 6.096
    )

    assert adapter.generate.call_count == 2

    assert not agent.planning_history[0]["success"]
    assert agent.planning_history[1]["success"]

    repair_messages = (
        adapter.generate.call_args_list[1].args[0]
    )

    assert "6.096" in repair_messages[1]["content"]


def test_agent_rejects_unrepaired_conversion():

    adapter = MagicMock()

    adapter.generate.return_value = json.dumps(
        make_plan(
            vehicle_count=3,
            spacing_m=20.0
        )
    )

    agent = AgentLoop(
        simulation_mode="uav",
        llm_adapter=adapter,
        max_plan_repairs=0
    )

    with pytest.raises(
        ValueError,
        match="Task requirement mismatch"
    ):

        agent.plan(
            "Create three UAVs twenty feet apart."
        )


def test_agent_rejects_unsupported_task_before_llm():

    adapter = MagicMock()

    agent = AgentLoop(
        simulation_mode="uav",
        llm_adapter=adapter
    )

    with pytest.raises(
        ValueError,
        match="Requested vehicle count"
    ):

        agent.plan("Create four UAVs.")

    adapter.generate.assert_not_called()


def test_invalid_plan_does_not_launch_simulator():

    adapter = MagicMock()

    adapter.generate.return_value = json.dumps(
        make_plan(
            vehicle_count=3,
            spacing_m=20.0
        )
    )

    agent = AgentLoop(
        simulation_mode="uav",
        llm_adapter=adapter,
        max_plan_repairs=0
    )

    agent.act = MagicMock()

    result = agent.run(
        "Create three UAVs twenty feet apart."
    )

    assert not result["success"]

    agent.act.assert_not_called()
