import subprocess
from unittest.mock import patch, ANY
import pytest
import os
from unittest.mock import patch
from simulation.gazebo.runtime_verifier import GazeboRuntimeVerifier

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

def test_required_px4_services():

    verifier = GazeboRuntimeVerifier()

    services = verifier.get_required_px4_services(
        "security_lab"
    )

    assert services == [
        "/world/security_lab/control",
        "/world/security_lab/create",
        "/world/security_lab/scene/info"
    ]

def test_px4_readiness_success():

    verifier = GazeboRuntimeVerifier()

    services = [
        "/world/security_lab/control",
        "/world/security_lab/create",
        "/world/security_lab/scene/info"
    ]

    with patch.object(
        verifier,
        "get_services",
        return_value=services
    ):

        result = verifier.verify_px4_readiness(
            "security_lab"
        )

    assert result["success"] is True

    assert result["missing_services"] == []

    assert result["world_name"] == "security_lab"

def test_px4_readiness_missing_create_service():

    verifier = GazeboRuntimeVerifier()

    services = [
        "/world/security_lab/control",
        "/world/security_lab/scene/info"
    ]

    with patch.object(
        verifier,
        "get_services",
        return_value=services
    ):

        result = verifier.verify_px4_readiness(
            "security_lab"
        )

    assert result["success"] is False

    assert result["missing_services"] == [
        "/world/security_lab/create"
    ]

def test_px4_readiness_all_services_missing():

    verifier = GazeboRuntimeVerifier()

    with patch.object(
        verifier,
        "get_services",
        return_value=[]
    ):

        result = verifier.verify_px4_readiness(
            "security_lab"
        )

    assert result["success"] is False

    assert len(result["missing_services"]) == 3

def test_px4_readiness_wrong_world():

    verifier = GazeboRuntimeVerifier()

    services = [
        "/world/default/control",
        "/world/default/create",
        "/world/default/scene/info"
    ]

    with patch.object(
        verifier,
        "get_services",
        return_value=services
    ):

        result = verifier.verify_px4_readiness(
            "security_lab"
        )

    assert result["success"] is False

    assert len(result["missing_services"]) == 3

def test_px4_readiness_query_failure():

    verifier = GazeboRuntimeVerifier()

    with patch.object(
        verifier,
        "get_services",
        side_effect=subprocess.TimeoutExpired(
            cmd="gz service -l",
            timeout=5
        )
    ):

        result = verifier.verify_px4_readiness(
            "security_lab"
        )

    assert result["success"] is False

    assert "query failed" in result["message"]

def test_wait_for_px4_readiness_success():

    verifier = GazeboRuntimeVerifier()

    expected_result = {
        "success": True,
        "message": "Ready."
    }

    with patch.object(
        verifier,
        "verify_px4_readiness",
        return_value=expected_result
    ):

        result = verifier.wait_for_px4_readiness(
            "security_lab"
        )

    assert result == expected_result

def test_wait_for_px4_readiness_retry():

    verifier = GazeboRuntimeVerifier()

    failed_result = {
        "success": False,
        "message": "Services missing."
    }

    successful_result = {
        "success": True,
        "message": "Ready."
    }

    with patch.object(
        verifier,
        "verify_px4_readiness",
        side_effect=[
            failed_result,
            successful_result
        ]
    ) as mock_verify:

        with patch(
            "simulation.gazebo.runtime_verifier.time.sleep"
        ):

            result = verifier.wait_for_px4_readiness(
                "security_lab"
            )

    assert result["success"] is True

    assert mock_verify.call_count == 2

def test_wait_for_px4_readiness_timeout():

    verifier = GazeboRuntimeVerifier()

    failed_result = {
        "success": False,
        "message": "Services missing."
    }

    with patch.object(
        verifier,
        "verify_px4_readiness",
        return_value=failed_result
    ):

        with patch(
            "simulation.gazebo.runtime_verifier.time.monotonic",
            side_effect=[0, 31]
        ):

            result = verifier.wait_for_px4_readiness(
                "security_lab",
                timeout=30
            )

    assert result["success"] is False

    assert "Timed out" in result["message"]

def test_wait_for_px4_readiness_invalid_configuration():

    verifier = GazeboRuntimeVerifier()

    with pytest.raises(
        ValueError,
        match="Timeout must be positive"
    ):

        verifier.wait_for_px4_readiness(
            "security_lab",
            timeout=0
        )

    with pytest.raises(
        ValueError,
        match="Poll interval must be positive"
    ):

        verifier.wait_for_px4_readiness(
            "security_lab",
            poll_interval=0
        )


def test_parse_model_output():

    verifier = GazeboRuntimeVerifier()

    output = (
        "Available models:\n"
        "    - ground_plane\n"
        "    - x500_0\n"
    )

    assert verifier.parse_model_output(output) == [
        "ground_plane",
        "x500_0"
    ]


def test_parse_multiple_vehicle_models():

    verifier = GazeboRuntimeVerifier()

    output = (
        "Available models:\n"
        "    - ground_plane\n"
        "    - x500_0\n"
        "    - x500_1\n"
        "    - x500_2\n"
    )

    assert verifier.parse_model_output(output) == [
        "ground_plane",
        "x500_0",
        "x500_1",
        "x500_2"
    ]


def test_parse_empty_model_output():

    verifier = GazeboRuntimeVerifier()

    assert verifier.parse_model_output("") == []


def test_parse_model_output_ignores_headers():

    verifier = GazeboRuntimeVerifier()

    output = (
        "Gazebo simulation\n"
        "Available models:\n"
        "    - x500_0\n"
        "Model query complete.\n"
    )

    assert verifier.parse_model_output(output) == [
        "x500_0"
    ]


def test_parse_model_output_removes_duplicates():

    verifier = GazeboRuntimeVerifier()

    output = (
        "Available models:\n"
        "    - x500_0\n"
        "    - x500_0\n"
        "    - ground_plane\n"
    )

    assert verifier.parse_model_output(output) == [
        "x500_0",
        "ground_plane"
    ]


def test_parse_model_output_handles_whitespace():

    verifier = GazeboRuntimeVerifier()

    output = (
        "\n"
        "    - x500_0   \n"
        "\t- ground_plane\n"
        "\n"
        "    - \n"
    )

    assert verifier.parse_model_output(output) == [
        "x500_0",
        "ground_plane"
    ]


def test_get_gazebo_models():

    verifier = GazeboRuntimeVerifier()

    completed_process = subprocess.CompletedProcess(
        args=["gz", "model", "--list"],
        returncode=0,
        stdout=(
            "Available models:\n"
            "    - ground_plane\n"
            "    - x500_0\n"
        ),
        stderr=""
    )

    with patch(
        "simulation.gazebo.runtime_verifier.subprocess.run",
        return_value=completed_process
    ) as mock_run:

        models = verifier.get_models()

    assert models == [
        "ground_plane",
        "x500_0"
    ]

    assert mock_run.call_args.args[0] == [
        "gz",
        "model",
        "--list"
    ]

    assert mock_run.call_args.kwargs["check"] is True

    assert mock_run.call_args.kwargs["capture_output"] is True

    assert mock_run.call_args.kwargs["text"] is True


def test_get_models_uses_partition():

    verifier = GazeboRuntimeVerifier(
        partition="experiment_001"
    )

    completed_process = subprocess.CompletedProcess(
        args=["gz", "model", "--list"],
        returncode=0,
        stdout="    - x500_0\n",
        stderr=""
    )

    with patch.dict(
        os.environ,
        {"GZ_PARTITION": "original_partition"}
    ):

        with patch(
            "simulation.gazebo.runtime_verifier.subprocess.run",
            return_value=completed_process
        ) as mock_run:

            verifier.get_models()

        environment = mock_run.call_args.kwargs["env"]

        assert environment["GZ_PARTITION"] == (
            "experiment_001"
        )

        assert os.environ["GZ_PARTITION"] == (
            "original_partition"
        )


def test_get_models_command_timeout():

    verifier = GazeboRuntimeVerifier(
        command_timeout=3
    )

    with patch(
        "simulation.gazebo.runtime_verifier.subprocess.run",
        side_effect=subprocess.TimeoutExpired(
            cmd=["gz", "model", "--list"],
            timeout=3
        )
    ) as mock_run:

        with pytest.raises(subprocess.TimeoutExpired):

            verifier.get_models()

    assert mock_run.call_args.kwargs["timeout"] == 3


def test_get_models_command_failure():

    verifier = GazeboRuntimeVerifier()

    with patch(
        "simulation.gazebo.runtime_verifier.subprocess.run",
        side_effect=subprocess.CalledProcessError(
            returncode=1,
            cmd=["gz", "model", "--list"]
        )
    ):

        with pytest.raises(subprocess.CalledProcessError):

            verifier.get_models()


def test_get_vehicle_models():

    verifier = GazeboRuntimeVerifier()

    with patch.object(
        verifier,
        "get_models",
        return_value=[
            "ground_plane",
            "x500_0",
            "building",
            "x500_1"
        ]
    ):

        vehicles = verifier.get_vehicle_models()

    assert vehicles == [
        "x500_0",
        "x500_1"
    ]


def test_get_vehicle_models_excludes_invalid_names():

    verifier = GazeboRuntimeVerifier()

    with patch.object(
        verifier,
        "get_models",
        return_value=[
            "x500_0",
            "x500_base",
            "x500_0_backup",
            "other_x500_0",
            "x500",
            "x500_12"
        ]
    ):

        vehicles = verifier.get_vehicle_models()

    assert vehicles == [
        "x500_0",
        "x500_12"
    ]


def test_get_vehicle_models_empty():

    verifier = GazeboRuntimeVerifier()

    with patch.object(
        verifier,
        "get_models",
        return_value=["ground_plane"]
    ):

        assert verifier.get_vehicle_models() == []


def test_get_vehicle_models_custom_type():

    verifier = GazeboRuntimeVerifier()

    with patch.object(
        verifier,
        "get_models",
        return_value=[
            "x500_0",
            "custom_uav_0",
            "custom_uav_1"
        ]
    ):

        vehicles = verifier.get_vehicle_models(
            model_type="custom_uav"
        )

    assert vehicles == [
        "custom_uav_0",
        "custom_uav_1"
    ]


def test_get_vehicle_models_invalid_type():

    verifier = GazeboRuntimeVerifier()

    for model_type in [
        "",
        None,
        123,
        "x500.*"
    ]:

        with pytest.raises(
            ValueError,
            match="Invalid vehicle model type"
        ):

            verifier.get_vehicle_models(
                model_type=model_type
            )


def test_verify_vehicle_identity_success():

    verifier = GazeboRuntimeVerifier()

    with patch.object(
        verifier,
        "get_models",
        return_value=[
            "ground_plane",
            "x500_0"
        ]
    ):

        result = verifier.verify_vehicle_identity(
            "x500_0"
        )

    assert result["success"] is True
    assert result["expected"] == "x500_0"
    assert result["actual"] == "x500_0"


def test_verify_vehicle_identity_missing():

    verifier = GazeboRuntimeVerifier()

    with patch.object(
        verifier,
        "get_models",
        return_value=["x500_0"]
    ):

        result = verifier.verify_vehicle_identity(
            "x500_1"
        )

    assert result["success"] is False
    assert result["expected"] == "x500_1"
    assert result["actual"] is None
    assert result["available_models"] == ["x500_0"]


def test_verify_vehicle_identity_exact_match():

    verifier = GazeboRuntimeVerifier()

    with patch.object(
        verifier,
        "get_models",
        return_value=["x500_10"]
    ):

        result = verifier.verify_vehicle_identity(
            "x500_1"
        )

    assert result["success"] is False


def test_verify_vehicle_identity_invalid_name():

    verifier = GazeboRuntimeVerifier()

    for name in ["", "   ", None, 123]:

        with pytest.raises(
            ValueError,
            match="Expected vehicle name is required"
        ):

            verifier.verify_vehicle_identity(name)


def test_verify_vehicle_identity_query_failure():

    verifier = GazeboRuntimeVerifier()

    with patch.object(
        verifier,
        "get_models",
        side_effect=subprocess.TimeoutExpired(
            cmd=["gz", "model", "--list"],
            timeout=5
        )
    ):

        result = verifier.verify_vehicle_identity(
            "x500_0"
        )

    assert result["success"] is False
    assert result["actual"] is None
    assert result["available_models"] is None
    assert "query failed" in result["message"]


def test_verify_runtime_vehicle_count_success():

    verifier = GazeboRuntimeVerifier()

    with patch.object(
        verifier,
        "get_models",
        return_value=[
            "ground_plane",
            "x500_0",
            "x500_1"
        ]
    ):

        result = verifier.verify_vehicle_count(2)

    assert result["success"] is True
    assert result["expected"] == 2
    assert result["actual"] == 2
    assert result["vehicles"] == [
        "x500_0",
        "x500_1"
    ]


def test_verify_runtime_vehicle_count_mismatch():

    verifier = GazeboRuntimeVerifier()

    with patch.object(
        verifier,
        "get_models",
        return_value=["x500_0"]
    ):

        result = verifier.verify_vehicle_count(3)

    assert result["success"] is False
    assert result["expected"] == 3
    assert result["actual"] == 1
    assert result["message"] == "Vehicle count mismatch."


def test_verify_runtime_vehicle_count_zero():

    verifier = GazeboRuntimeVerifier()

    with patch.object(
        verifier,
        "get_models",
        return_value=["ground_plane"]
    ):

        result = verifier.verify_vehicle_count(0)

    assert result["success"] is True
    assert result["actual"] == 0
    assert result["vehicles"] == []


def test_verify_runtime_vehicle_count_invalid():

    verifier = GazeboRuntimeVerifier()

    for count in [-1, 1.5, "1", None, True]:

        with pytest.raises(
            ValueError,
            match="non-negative integer"
        ):

            verifier.verify_vehicle_count(count)


def test_verify_runtime_vehicle_count_query_failure():

    verifier = GazeboRuntimeVerifier()

    with patch.object(
        verifier,
        "get_models",
        side_effect=OSError(
            "Gazebo command unavailable."
        )
    ):

        result = verifier.verify_vehicle_count(1)

    assert result["success"] is False
    assert result["expected"] == 1
    assert result["actual"] is None
    assert result["vehicles"] is None
    assert "query failed" in result["message"]


def test_get_gazebo_topics():

    verifier = GazeboRuntimeVerifier()

    completed_process = subprocess.CompletedProcess(
        args=["gz", "topic", "-l"],
        returncode=0,
        stdout=(
            "/clock\n"
            "/world/security_lab/clock\n"
            "/model/x500_0/command/motor_speed\n"
        ),
        stderr=""
    )

    with patch(
        "simulation.gazebo.runtime_verifier.subprocess.run",
        return_value=completed_process
    ) as mock_run:

        topics = verifier.get_topics()

    assert topics == [
        "/clock",
        "/world/security_lab/clock",
        "/model/x500_0/command/motor_speed"
    ]

    assert mock_run.call_args.args[0] == [
        "gz", "topic", "-l"
    ]

    assert mock_run.call_args.kwargs["check"] is True
    assert mock_run.call_args.kwargs["text"] is True
    assert mock_run.call_args.kwargs["capture_output"] is True


def test_get_topics_filters_output():

    verifier = GazeboRuntimeVerifier()

    completed_process = subprocess.CompletedProcess(
        args=["gz", "topic", "-l"],
        returncode=0,
        stdout=(
            "Available topics:\n"
            "   /clock   \n"
            "\n"
            "/clock\n"
            "/world/security_lab/clock\n"
            "Query complete.\n"
        ),
        stderr=""
    )

    with patch(
        "simulation.gazebo.runtime_verifier.subprocess.run",
        return_value=completed_process
    ):

        topics = verifier.get_topics()

    assert topics == [
        "/clock",
        "/world/security_lab/clock"
    ]


def test_get_topics_empty_output():

    verifier = GazeboRuntimeVerifier()

    completed_process = subprocess.CompletedProcess(
        args=["gz", "topic", "-l"],
        returncode=0,
        stdout="",
        stderr=""
    )

    with patch(
        "simulation.gazebo.runtime_verifier.subprocess.run",
        return_value=completed_process
    ):

        assert verifier.get_topics() == []


def test_get_topics_uses_partition():

    verifier = GazeboRuntimeVerifier(
        partition="experiment_001"
    )

    completed_process = subprocess.CompletedProcess(
        args=["gz", "topic", "-l"],
        returncode=0,
        stdout="/clock\n",
        stderr=""
    )

    with patch.dict(
        os.environ,
        {"GZ_PARTITION": "original_partition"}
    ):

        with patch(
            "simulation.gazebo.runtime_verifier.subprocess.run",
            return_value=completed_process
        ) as mock_run:

            verifier.get_topics()

        environment = mock_run.call_args.kwargs["env"]

        assert environment["GZ_PARTITION"] == (
            "experiment_001"
        )

        assert os.environ["GZ_PARTITION"] == (
            "original_partition"
        )


def test_get_topics_timeout():

    verifier = GazeboRuntimeVerifier(
        command_timeout=3
    )

    with patch(
        "simulation.gazebo.runtime_verifier.subprocess.run",
        side_effect=subprocess.TimeoutExpired(
            cmd=["gz", "topic", "-l"],
            timeout=3
        )
    ) as mock_run:

        with pytest.raises(subprocess.TimeoutExpired):

            verifier.get_topics()

    assert mock_run.call_args.kwargs["timeout"] == 3


def test_get_vehicle_topics():

    verifier = GazeboRuntimeVerifier()

    topics = [
        "/clock",
        "/model/x500_0/command/motor_speed",
        "/model/x500_1/command/motor_speed",
        "/world/security_lab/model/x500_0/link/base_link/sensor/imu"
    ]

    with patch.object(
        verifier,
        "get_topics",
        return_value=topics
    ):

        result = verifier.get_vehicle_topics("x500_0")

    assert result == [
        "/model/x500_0/command/motor_speed",
        "/world/security_lab/model/x500_0/link/base_link/sensor/imu"
    ]


def test_get_vehicle_topics_exact_name():

    verifier = GazeboRuntimeVerifier()

    with patch.object(
        verifier,
        "get_topics",
        return_value=[
            "/model/x500_1/command/motor_speed",
            "/model/x500_10/command/motor_speed",
            "/model/other_x500_1/command/motor_speed"
        ]
    ):

        result = verifier.get_vehicle_topics("x500_1")

    assert result == [
        "/model/x500_1/command/motor_speed"
    ]


def test_get_vehicle_topics_specific_world():

    verifier = GazeboRuntimeVerifier()

    with patch.object(
        verifier,
        "get_topics",
        return_value=[
            "/world/security_lab/model/x500_0/imu",
            "/world/research_lab/model/x500_0/imu",
            "/model/x500_0/command/motor_speed"
        ]
    ):

        result = verifier.get_vehicle_topics(
            vehicle_name="x500_0",
            world_name="security_lab"
        )

    assert result == [
        "/world/security_lab/model/x500_0/imu",
        "/model/x500_0/command/motor_speed"
    ]


def test_get_vehicle_topics_missing_vehicle():

    verifier = GazeboRuntimeVerifier()

    with patch.object(
        verifier,
        "get_topics",
        return_value=[
            "/clock",
            "/model/x500_0/command/motor_speed"
        ]
    ):

        assert verifier.get_vehicle_topics(
            "x500_1"
        ) == []


def test_get_vehicle_topics_invalid_configuration():

    verifier = GazeboRuntimeVerifier()

    for name in ["", None, 123, "x500.*"]:

        with pytest.raises(
            ValueError,
            match="Invalid vehicle name"
        ):

            verifier.get_vehicle_topics(name)

    for world in ["", 123, "invalid/world"]:

        with pytest.raises(
            ValueError,
            match="Invalid world name"
        ):

            verifier.get_vehicle_topics(
                "x500_0",
                world_name=world
            )


def test_verify_required_topics_success():

    verifier = GazeboRuntimeVerifier()

    required = [
        "/model/x500_0/imu",
        "/model/x500_0/pressure"
    ]

    with patch.object(
        verifier,
        "get_topics",
        return_value=["/clock"] + required
    ):

        result = verifier.verify_required_topics(
            required
        )

    assert result["success"] is True
    assert result["required_topics"] == required
    assert result["missing_topics"] == []


def test_verify_required_topics_missing():

    verifier = GazeboRuntimeVerifier()

    with patch.object(
        verifier,
        "get_topics",
        return_value=["/model/x500_0/imu"]
    ):

        result = verifier.verify_required_topics([
            "/model/x500_0/imu",
            "/model/x500_0/pressure"
        ])

    assert result["success"] is False

    assert result["missing_topics"] == [
        "/model/x500_0/pressure"
    ]


def test_verify_required_topics_exact_match():

    verifier = GazeboRuntimeVerifier()

    with patch.object(
        verifier,
        "get_topics",
        return_value=[
            "/model/x500_10/imu",
            "/model/x500_1/imu_backup"
        ]
    ):

        result = verifier.verify_required_topics([
            "/model/x500_1/imu"
        ])

    assert result["success"] is False

    assert result["missing_topics"] == [
        "/model/x500_1/imu"
    ]


def test_verify_required_topics_invalid():

    verifier = GazeboRuntimeVerifier()

    for required in [
        [],
        None,
        "/clock",
        [123],
        [""],
        ["clock"],
        ["/"],
        ["/invalid topic"]
    ]:

        with pytest.raises(ValueError):

            verifier.verify_required_topics(required)


def test_verify_required_topics_query_failure():

    verifier = GazeboRuntimeVerifier()

    with patch.object(
        verifier,
        "get_topics",
        side_effect=OSError(
            "Gazebo command unavailable."
        )
    ):

        result = verifier.verify_required_topics([
            "/model/x500_0/imu"
        ])

    assert result["success"] is False
    assert result["available_topics"] is None
    assert result["missing_topics"] is None
    assert "query failed" in result["message"]
