from __future__ import annotations

import sys

import pytest

from dpo4desk.backend import (
    BackendUnavailableError,
    ConnectionFailedError,
    DataDecodeError,
    InstrumentIdentity,
    NotConnectedError,
    TektronixDriverBackend,
)
from tests.backend_contract_cases import (
    assert_backend_contract,
    assert_file_operations_contract,
)
from tests.fake_driver import FakeScope, make_fake_driver_module


@pytest.fixture
def fake_driver(monkeypatch):
    FakeScope.instances.clear()
    module = make_fake_driver_module()
    monkeypatch.setitem(sys.modules, "dpo4000_utils", module)
    return module


def test_adapter_satisfies_backend_contract_with_fake_driver(fake_driver) -> None:
    assert_backend_contract(TektronixDriverBackend())


def test_adapter_satisfies_file_operations_contract(tmp_path, fake_driver) -> None:
    assert_file_operations_contract(TektronixDriverBackend(), tmp_path)


def test_adapter_returns_gui_identity_not_driver_object(fake_driver) -> None:
    backend = TektronixDriverBackend()
    identity = backend.connect("USB0::0x0699::0x0401::FAKE0001::INSTR")
    assert isinstance(identity, InstrumentIdentity)
    assert not isinstance(identity, FakeScope)
    capabilities = backend.capabilities()
    assert capabilities.is_simulated is False
    assert capabilities.name == "dpo4000-utils"
    backend.disconnect()


def test_adapter_cleans_up_after_partial_connect(fake_driver, monkeypatch) -> None:
    def fail_identity(self):
        raise fake_driver.DPOConnectionError("identity read failed")

    monkeypatch.setattr(FakeScope, "query_identity", fail_identity)
    backend = TektronixDriverBackend()
    with pytest.raises(ConnectionFailedError, match="identity read failed"):
        backend.connect("USB0::0x0699::0x0401::FAKE0001::INSTR")
    assert not backend.connected
    scope = FakeScope.instances[-1]
    assert scope.connect_calls == 1
    assert scope.disconnect_calls == 1


def test_adapter_maps_driver_not_connected_error(fake_driver, monkeypatch) -> None:
    backend = TektronixDriverBackend()
    backend.connect("USB0::0x0699::0x0401::FAKE0001::INSTR")

    def fail_identity(self):
        raise fake_driver.DPONotConnectedError("transport disappeared")

    monkeypatch.setattr(FakeScope, "query_identity", fail_identity)
    with pytest.raises(NotConnectedError, match="transport disappeared"):
        backend.query_identity()


def test_adapter_rejects_malformed_waveform_payload(fake_driver, monkeypatch) -> None:
    backend = TektronixDriverBackend()
    backend.connect("USB0::0x0699::0x0401::FAKE0001::INSTR")

    def malformed(self, channel, **kwargs):
        return object()

    monkeypatch.setattr(FakeScope, "read_channel_waveform_data", malformed)
    with pytest.raises(DataDecodeError):
        backend.read_waveform(1)


def test_adapter_reports_missing_driver(monkeypatch) -> None:
    monkeypatch.setitem(sys.modules, "dpo4000_utils", None)
    backend = TektronixDriverBackend()
    with pytest.raises(BackendUnavailableError):
        backend.connect("USB0::0x0699::0x0401::FAKE0001::INSTR")
