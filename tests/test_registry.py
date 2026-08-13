from f150_obd.registry import DefinitionRegistry


def test_standard_pid_has_provenance():
    registry = DefinitionRegistry()
    rpm = registry.lookup("01", "0C")
    assert rpm is not None
    assert rpm["id"] == "sae.j1979.01.0c"
    assert rpm["confidence"] == "authoritative"
    assert rpm["source_id"] == "SAE J1979_200204"


def test_experimental_ford_identifier_is_quarantined():
    registry = DefinitionRegistry()
    candidate = registry.lookup("22", "114E")
    assert candidate is not None
    assert candidate["confidence"] == "rejected_on_vehicle"
    assert candidate["formula"] is None
