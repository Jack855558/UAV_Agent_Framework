import pytest

from unittest.mock import patch

from agent.loop import AgentLoop

def test_agent_skips_verification_after_failure():

    agent = AgentLoop(
        simulation_mode="real",
        max_iterations=1
    )

    with (
        patch.object(
            agent.real_gazebo_tool,
            "execute",
            return_value={
                "success": False,
                "message": "Launch failed."
            }
        ),
        patch.object(
            agent.real_gazebo_tool,
            "verify"
        ) as mock_verify
    ):

        result = agent.run(
            "Create a Gazebo world."
        )

    assert result["success"] is False

    mock_verify.assert_not_called()

    assert (
        "Verification skipped"
        in result["verification"]["message"]
    )

def test_agent_cleans_up_after_tool_exception():

    agent = AgentLoop(
        simulation_mode="real"
    )

    with (
        patch.object(
            agent.real_gazebo_tool,
            "execute",
            side_effect=RuntimeError(
                "Unexpected tool failure."
            )
        ),
        patch.object(
            agent.real_gazebo_tool,
            "stop"
        ) as mock_stop
    ):

        with pytest.raises(
            RuntimeError,
            match="Unexpected tool failure."
        ):

            agent.run(
                "Create a Gazebo world."
            )

    assert mock_stop.call_count == 2

def test_agent_cleans_up_after_verification_exception():

    agent = AgentLoop(
        simulation_mode="real"
    )

    with (
        patch.object(
            agent.real_gazebo_tool,
            "execute",
            return_value={
                "success": True,
                "message": "Gazebo launched."
            }
        ),
        patch.object(
            agent.real_gazebo_tool,
            "verify",
            side_effect=RuntimeError(
                "Verification crashed."
            )
        ),
        patch.object(
            agent.real_gazebo_tool,
            "stop"
        ) as mock_stop
    ):

        with pytest.raises(
            RuntimeError,
            match="Verification crashed."
        ):

            agent.run(
                "Create a Gazebo world."
            )

    assert mock_stop.call_count == 2

def test_agent_cleans_up_after_keyboard_interrupt():

    agent = AgentLoop(
        simulation_mode="real"
    )

    with (
        patch.object(
            agent.real_gazebo_tool,
            "execute",
            side_effect=KeyboardInterrupt()
        ),
        patch.object(
            agent.real_gazebo_tool,
            "stop"
        ) as mock_stop
    ):

        with pytest.raises(KeyboardInterrupt):

            agent.run(
                "Create a Gazebo world."
            )

    assert mock_stop.call_count == 2

def test_agent_preserves_original_exception():

    agent = AgentLoop(
        simulation_mode="real"
    )

    with (
        patch.object(
            agent,
            "_run_task",
            side_effect=ValueError(
                "Original execution error."
            )
        ),
        patch.object(
            agent,
            "cleanup_simulation",
            side_effect=RuntimeError(
                "Cleanup failed."
            )
        )
    ):

        with pytest.raises(
            ValueError,
            match="Original execution error."
        ) as error:

            agent.run(
                "Create a Gazebo world."
            )

    assert any(
        "Cleanup failed." in note
        for note in error.value.__notes__
    )

def test_protected_run_preserves_successful_simulation():

    agent = AgentLoop(
        simulation_mode="real"
    )

    expected_result = {
        "success": True,
        "status": "success"
    }

    with (
        patch.object(
            agent,
            "_run_task",
            return_value=expected_result
        ),
        patch.object(
            agent,
            "cleanup_simulation"
        ) as mock_cleanup
    ):

        result = agent.run(
            "Create a Gazebo world."
        )

    assert result == expected_result

    mock_cleanup.assert_not_called()

