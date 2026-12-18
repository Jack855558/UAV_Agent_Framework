from unittest.mock import patch

from simulation.gazebo.process_manager import (
    GazeboProcessManager
)

from simulation.gazebo.runtime_verifier import (
    GazeboRuntimeVerifier
)

from simulation.gazebo.world_tool import (
    RealGazeboWorldTool
)

def test_gazebo_manager_generates_partition():

    manager = GazeboProcessManager()

    assert manager.partition.startswith(
        "uav_agent_"
    )

def test_gazebo_managers_have_unique_partitions():

    first_manager = GazeboProcessManager()

    second_manager = GazeboProcessManager()

    assert (
        first_manager.partition
        != second_manager.partition
    )

def test_gazebo_manager_accepts_custom_partition():

    manager = GazeboProcessManager(
        partition="research_partition"
    )

    assert manager.partition == "research_partition"

def test_runtime_verifier_uses_partition():

    verifier = GazeboRuntimeVerifier(
        partition="research_partition"
    )

    with patch(
        "simulation.gazebo.runtime_verifier.subprocess.run"
    ) as mock_run:

        mock_run.return_value.stdout = ""

        verifier.get_services()

        environment = mock_run.call_args.kwargs["env"]

        assert (
            environment["GZ_PARTITION"]
            == "research_partition"
        )

def test_real_gazebo_tool_shares_partition():

    tool = RealGazeboWorldTool()

    assert (
        tool.process_manager.partition
        == tool.runtime_verifier.partition
    )