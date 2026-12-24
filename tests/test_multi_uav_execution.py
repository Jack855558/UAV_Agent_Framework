
import pytest

from unittest.mock import MagicMock

from agent.loop import AgentLoop
from simulation.uav_simulation_tool import UAVSimulationTool


def make_tool():

    coordinator = MagicMock()
    coordinator.vehicle_count = 1

    coordinator.start.return_value = {
        "success": True
    }

    coordinator.start_swarm.return_value = {
        "success": True
    }

    coordinator.verify_simulation.return_value = {
        "success": True
    }

    coordinator.verify_swarm.return_value = {
        "success": True
    }

    return UAVSimulationTool(coordinator=coordinator)


def make_inputs(**kwargs):

    return {
        "world_name": "swarm_lab",
        **kwargs
    }


def make_action(**kwargs):

    return {
        "tool": "create_uav_simulation",
        "inputs": make_inputs(**kwargs)
    }


def test_legacy_configuration_preserved():

    tool = make_tool()

    assert tool.validate_inputs(make_inputs()) == {
        "world_name": "swarm_lab",
        "headless": True,
        "readiness_timeout": 30
    }


def test_multi_uav_configuration():

    tool = make_tool()

    configuration = tool.validate_inputs(
        make_inputs(
            vehicle_count=3,
            spacing_m=3.048
        )
    )

    assert configuration["vehicle_count"] == 3
    assert configuration["spacing_m"] == 3.048


@pytest.mark.parametrize(
    "count",
    [0, 4, True, 2.5, "3", None]
)
def test_invalid_vehicle_count(count):

    tool = make_tool()

    result = tool.execute(
        make_inputs(vehicle_count=count)
    )

    assert not result["success"]
    assert result["stage"] == "validation"

    tool.coordinator.start.assert_not_called()
    tool.coordinator.start_swarm.assert_not_called()


@pytest.mark.parametrize(
    "spacing",
    [0, -1, 21, True, "3", float("nan")]
)
def test_invalid_vehicle_spacing(spacing):

    tool = make_tool()

    result = tool.execute(
        make_inputs(
            vehicle_count=3,
            spacing_m=spacing
        )
    )

    assert not result["success"]
    assert result["stage"] == "validation"

    tool.coordinator.start_swarm.assert_not_called()


def test_single_uav_uses_original_start():

    tool = make_tool()

    result = tool.execute(make_inputs())

    assert result["success"]

    tool.coordinator.start.assert_called_once_with(
        world_name="swarm_lab",
        headless=True,
        readiness_timeout=30
    )

    tool.coordinator.start_swarm.assert_not_called()


@pytest.mark.parametrize("count", [2, 3])
def test_multi_uav_uses_swarm_start(count):

    tool = make_tool()

    result = tool.execute(
        make_inputs(
            vehicle_count=count,
            spacing_m=3.048,
            headless=False,
            readiness_timeout=60
        )
    )

    assert result["success"]

    tool.coordinator.start_swarm.assert_called_once_with(
        world_name="swarm_lab",
        vehicle_count=count,
        spacing_m=3.048,
        headless=False,
        readiness_timeout=60
    )

    tool.coordinator.start.assert_not_called()


def test_swarm_startup_failure():

    tool = make_tool()

    tool.coordinator.start_swarm.side_effect = (
        RuntimeError("Controlled startup failure")
    )

    result = tool.execute(
        make_inputs(vehicle_count=3)
    )

    assert not result["success"]
    assert result["stage"] == "startup"


def test_single_uav_verification_preserved():

    tool = make_tool()

    result = tool.verify("swarm_lab")

    assert result["success"]

    tool.coordinator.verify_simulation.assert_called_once()

    tool.coordinator.verify_swarm.assert_not_called()


def test_swarm_verification_uses_expected_requirements():

    tool = make_tool()

    result = tool.verify(
        expected_world="swarm_lab",
        expected_count=3,
        expected_spacing=3.048
    )

    assert result["success"]

    tool.coordinator.verify_swarm.assert_called_once_with(
        expected_world="swarm_lab",
        expected_count=3,
        expected_spacing=3.048,
        required_sensors=None,
        sample_interval=1.0
    )


def test_swarm_verification_failure_preserved():

    tool = make_tool()

    tool.coordinator.verify_swarm.return_value = {
        "success": False,
        "failed_checks": ["spacing"]
    }

    result = tool.verify(
        "swarm_lab",
        expected_count=3,
        expected_spacing=3.048
    )

    assert not result["success"]
    assert "spacing" in result["failed_checks"]


def test_swarm_status_reporting():

    tool = make_tool()

    tool.coordinator.vehicle_count = 3

    tool.get_status()

    tool.coordinator.get_swarm_status.assert_called_once()


def test_agent_synchronizes_three_vehicles():

    agent = AgentLoop(simulation_mode="uav")

    agent.uav_simulation_tool.verify = MagicMock(
        return_value={
            "success": True,
            "checks": {
                "world": {
                    "actual": "swarm_lab"
                },
                "vehicle_count": {
                    "actual": 3,
                    "vehicles": [
                        "x500_0",
                        "x500_1",
                        "x500_2"
                    ]
                }
            }
        }
    )

    result = agent.verify_uav_simulation(
        "swarm_lab",
        expected_count=3,
        expected_spacing=3.048
    )

    assert result["success"]

    state = agent.simulation_state.get_state()

    assert state["running"]

    assert state["vehicles"] == [
        "x500_0",
        "x500_1",
        "x500_2"
    ]

    agent.uav_simulation_tool.verify.assert_called_once_with(
        expected_world="swarm_lab",
        expected_count=3,
        expected_spacing=3.048
    )


@pytest.mark.parametrize(
    "change",
    [
        {"world_name": "different_world"},
        {"vehicle_count": 2},
        {"spacing_m": 5.0},
        {"headless": True}
    ]
)
def test_repair_cannot_change_requirements(change):

    agent = AgentLoop(simulation_mode="uav")

    original = {
        "vehicle_count": 3,
        "spacing_m": 3.048,
        "headless": False
    }

    previous = make_action(**original)

    revised = make_action(**{
        **original,
        **change
    })

    with pytest.raises(
        ValueError,
        match="experiment requirement"
    ):

        agent.validate_execution_repair_requirements(
            previous,
            revised
        )


def test_repair_can_change_readiness_timeout():

    agent = AgentLoop(simulation_mode="uav")

    previous = make_action(
        vehicle_count=3,
        spacing_m=3.048,
        readiness_timeout=30
    )

    revised = make_action(
        vehicle_count=3,
        spacing_m=3.048,
        readiness_timeout=60
    )

    agent.validate_execution_repair_requirements(
        previous,
        revised
    )


def test_repair_preserves_implicit_defaults():

    agent = AgentLoop(simulation_mode="uav")

    previous = make_action()

    revised = make_action(
        vehicle_count=1,
        spacing_m=3.0,
        headless=True,
        readiness_timeout=60
    )

    agent.validate_execution_repair_requirements(
        previous,
        revised
    )
