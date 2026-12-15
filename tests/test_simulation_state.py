from simulation.state import SimulationState


def test_simulation_state_reset():

    state = SimulationState()

    state.create_world("old_world")
    state.vehicles.append("drone_1")
    state.running = True

    state.reset()

    assert state.world_name is None
    assert state.vehicles == []
    assert state.running is False