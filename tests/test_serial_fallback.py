"""A stop with no mount's lead there is never sent down another device's (31 December 2026)."""
import pytest

import host


@pytest.mark.skipif(host.WINDOWS, reason="Windows never guesses a port")
def test_only_a_lead_the_system_cannot_name_is_guessed(tmp_path, monkeypatch):
    lead = tmp_path / "ttyUSB0"
    lead.touch()
    (tmp_path / "by-id").mkdir()
    monkeypatch.setattr(host, "FIRST_LEAD", str(lead))
    monkeypatch.setattr(host, "NAMED_LEADS", str(tmp_path / "by-id" / "*"))
    assert host.serial_fallback() == str(lead)              # no name: it may be the mount's
    (tmp_path / "by-id" / "usb-1a86_USB_Serial-if00-port0").symlink_to(lead)
    assert host.serial_fallback() is None                   # named, and not as the mount's lead is
