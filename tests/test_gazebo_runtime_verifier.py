import subprocess
from unittest.mock import patch, ANY

from simulation.gazebo.runtime_verifier import (
    GazeboRuntimeVerifier
)

def test_runtime_verifier_gets_services():

    verifier = GazeboRuntimeVerifier()

    with patch(
        "simulation.gazebo.runtime_verifier.subprocess.run"
    ) as mock_run:

        mock_run.return_value.stdout = (
            "/gazebo/worlds\n"
            "/world/research_lab/control\n"
        )

        services = verifier.get_services()

        assert services == [
            "/gazebo/worlds",
            "/world/research_lab/control"
        ]

        mock_run.assert_called_once_with(
            ["gz", "service", "-l"],
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
            env=ANY
        )

def test_runtime_verifier_confirms_world():

    verifier = GazeboRuntimeVerifier()

    with patch.object(
        verifier,
        "get_services",
        return_value=[
            "/world/research_lab/control"
        ]
    ):

        result = verifier.verify_world(
            "research_lab"
        )

    assert result["success"] is True

    assert result["actual"] == "research_lab"

def test_runtime_verifier_rejects_wrong_world():

    verifier = GazeboRuntimeVerifier()

    with patch.object(
        verifier,
        "get_services",
        return_value=[
            "/world/research_lab_backup/control"
        ]
    ):

        result = verifier.verify_world(
            "research_lab"
        )

    assert result["success"] is False

    assert result["actual"] is None

def test_runtime_verifier_handles_query_failure():

    verifier = GazeboRuntimeVerifier()

    with patch.object(
        verifier,
        "get_services",
        side_effect=subprocess.TimeoutExpired(
            cmd=["gz", "service", "-l"],
            timeout=5
        )
    ):

        result = verifier.verify_world(
            "research_lab"
        )

    assert result["success"] is False

    assert "query failed" in result["message"]

def test_runtime_verifier_waits_for_world():

    verifier = GazeboRuntimeVerifier()

    with patch.object(
        verifier,
        "get_services",
        side_effect=[
            [],
            [],
            ["/world/research_lab/control"]
        ]
    ) as mock_services:

        result = verifier.wait_for_world(
            "research_lab",
            timeout=5,
            poll_interval=0
        )

    assert result["success"] is True

    assert mock_services.call_count == 3

def test_runtime_verifier_respects_timeout():

    verifier = GazeboRuntimeVerifier()

    with patch.object(
        verifier,
        "get_services",
        return_value=[]
    ):

        result = verifier.wait_for_world(
            "research_lab",
            timeout=0
        )

    assert result["success"] is False

    assert "Timed out" in result["message"]