from dpo4desk.backend import ScopeBackend, TektronixDriverBackend


def test_driver_backend_starts_disconnected() -> None:
    backend = TektronixDriverBackend()
    assert not backend.connected
    assert isinstance(backend, ScopeBackend)


def test_driver_backend_rejects_identity_without_connection() -> None:
    backend = TektronixDriverBackend()
    try:
        backend.query_identity()
    except RuntimeError as exc:
        assert "not connected" in str(exc)
    else:
        raise AssertionError("query_identity must reject a disconnected backend")
