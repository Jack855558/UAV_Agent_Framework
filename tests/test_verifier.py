from verification.verifier import SimulationVerifier


def test_world_verification_succeeds():

    verifier = SimulationVerifier()

    state = {
        "world_name": "test_world"
    }

    result = verifier.verify_world_name(
        state, "test_world"
    )

    assert result["success"] is True
    assert result["expected"] == "test_world"
    assert result["actual"] == "test_world"


def test_world_verification_fails():

    verifier = SimulationVerifier()

    state = {
        "world_name": "wrong_world"
    }

    result = verifier.verify_world_name(
        state, "test_world"
    )

    assert result["success"] is False
    assert result["expected"] == "test_world"
    assert result["actual"] == "wrong_world"