
from unittest.mock import MagicMock

from agent.loop import AgentLoop


def make_status(
    gazebo_running=True,
    px4_running=True
):

    return {
        "world_name": "security_lab",
        "world_file": "simulation/worlds/security_lab.sdf",
        "partition": "test_partition",
        "running": gazebo_running and px4_running,
        "gazebo": {
            "running": gazebo_running,
            "pid": 1001 if gazebo_running else None,
            "exit_code": None if gazebo_running else 1
        },
        "px4": {
            "running": px4_running,
            "pid": 1002 if px4_running else None,
            "exit_code": None if px4_running else 1
        }
    }


def make_agent(status, previously_running=True):

    agent = AgentLoop(
        simulation_mode="uav"
    )

    agent.uav_simulation_tool.get_status = MagicMock(
        return_value=status
    )

    agent.simulation_state.create_world(
        "security_lab"
    )

    if previously_running:

        agent.simulation_state.mark_running()

    return agent


def test_uav_status_uses_correct_tool():

    agent = make_agent(make_status())

    agent.refresh_simulation_status()

    agent.uav_simulation_tool.get_status.assert_called_once()


def test_uav_status_both_processes_running():

    agent = make_agent(make_status())

    status = agent.refresh_simulation_status()

    assert status["running"] is True

    assert status["unexpected_termination"] is False

    assert agent.simulation_state.running is True


def test_uav_status_detects_px4_termination():

    agent = make_agent(
        make_status(
            gazebo_running=True,
            px4_running=False
        )
    )

    status = agent.refresh_simulation_status()

    assert status["running"] is False

    assert status["gazebo"]["running"] is True

    assert status["px4"]["running"] is False

    assert status["unexpected_termination"] is True


def test_uav_status_detects_gazebo_termination():

    agent = make_agent(
        make_status(
            gazebo_running=False,
            px4_running=True
        )
    )

    status = agent.refresh_simulation_status()

    assert status["running"] is False

    assert status["gazebo"]["running"] is False

    assert status["px4"]["running"] is True

    assert status["unexpected_termination"] is True


def test_uav_status_detects_both_processes_stopped():

    agent = make_agent(
        make_status(
            gazebo_running=False,
            px4_running=False
        )
    )

    status = agent.refresh_simulation_status()

    assert status["running"] is False

    assert status["unexpected_termination"] is True


def test_uav_status_updates_internal_state():

    agent = make_agent(
        make_status(px4_running=False)
    )

    agent.refresh_simulation_status()

    assert agent.simulation_state.running is False


def test_uav_status_preserves_process_information():

    original = make_status()

    agent = make_agent(original)

    status = agent.refresh_simulation_status()

    assert status["gazebo"] == original["gazebo"]

    assert status["px4"] == original["px4"]

    assert status["gazebo"]["pid"] == 1001

    assert status["px4"]["pid"] == 1002


def test_uav_status_preserves_world_information():

    original = make_status()

    agent = make_agent(original)

    status = agent.refresh_simulation_status()

    assert status["world_name"] == original["world_name"]

    assert status["world_file"] == original["world_file"]

    assert status["partition"] == original["partition"]


def test_uav_status_expected_stop_is_not_unexpected():

    agent = make_agent(
        make_status(
            gazebo_running=False,
            px4_running=False
        ),
        previously_running=False
    )

    status = agent.refresh_simulation_status()

    assert status["running"] is False

    assert status["unexpected_termination"] is False


def test_uav_status_does_not_mark_unverified_running():

    agent = make_agent(
        make_status(),
        previously_running=False
    )

    status = agent.refresh_simulation_status()

    assert status["running"] is True

    assert agent.simulation_state.running is False


def test_real_status_remains_supported():

    agent = AgentLoop(
        simulation_mode="real"
    )

    agent.real_gazebo_tool.get_status = MagicMock(
        return_value={
            "status": "running",
            "running": True,
            "pid": 1001,
            "exit_code": None
        }
    )

    agent.simulation_state.create_world(
        "research_lab"
    )

    agent.simulation_state.mark_running()

    status = agent.refresh_simulation_status()

    assert status["running"] is True

    assert status["pid"] == 1001

    assert status["unexpected_termination"] is False

    agent.real_gazebo_tool.get_status.assert_called_once()


def test_mock_status_remains_supported():

    agent = AgentLoop(
        simulation_mode="mock"
    )

    status = agent.refresh_simulation_status()

    assert status == {
        "status": "mock",
        "running": False,
        "pid": None,
        "exit_code": None,
        "unexpected_termination": False
    }
