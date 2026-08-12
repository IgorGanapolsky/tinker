"""Regression coverage for ``_default_pyqwest_transport``.

pyqwest 0.7.0 added ``tls_include_system_certs``, defaulting to ``False``. A
client built without passing it stops trusting OS trust-store CAs, breaking
TLS-intercepting proxies/VPNs with ``invalid peer certificate: UnknownIssuer``
(see https://github.com/thinking-machines-lab/tinker/issues/51). The fix opts
back in when the kwarg exists and falls back for pyqwest < 0.7.0, which
rejects the kwarg with a ``TypeError``. This had no direct test coverage.
"""

import sys
import types
from unittest import mock

from tinker._base_client import _default_pyqwest_transport


def _install_fake_pyqwest(http_transport):
    fake_pyqwest = types.ModuleType("pyqwest")
    fake_pyqwest.HTTPTransport = http_transport

    fake_pyqwest_httpx = types.ModuleType("pyqwest.httpx")
    fake_pyqwest_httpx.AsyncPyqwestTransport = lambda transport: transport

    return mock.patch.dict(
        sys.modules, {"pyqwest": fake_pyqwest, "pyqwest.httpx": fake_pyqwest_httpx}
    )


def test_enables_system_certs_when_pyqwest_supports_the_kwarg():
    calls = []

    def http_transport(**kwargs):
        calls.append(kwargs)
        return "transport-sentinel"

    with _install_fake_pyqwest(http_transport):
        result = _default_pyqwest_transport()

    assert calls == [{"tls_include_system_certs": True}]
    assert result == "transport-sentinel"


def test_falls_back_for_pyqwest_versions_that_reject_the_kwarg():
    calls = []

    def http_transport(**kwargs):
        calls.append(kwargs)
        if kwargs:
            raise TypeError(
                "HTTPTransport() got an unexpected keyword argument 'tls_include_system_certs'"
            )
        return "transport-sentinel"

    with _install_fake_pyqwest(http_transport):
        result = _default_pyqwest_transport()

    assert calls == [{"tls_include_system_certs": True}, {}]
    assert result == "transport-sentinel"
