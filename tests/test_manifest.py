"""Shape checks for the component metadata."""
import ast
import json
from pathlib import Path

COMPONENT = (
    Path(__file__).parent.parent
    / "custom_components"
    / "momcozy_ble_pump"
)


def test_manifest_fields():
    manifest = json.loads((COMPONENT / "manifest.json").read_text())
    assert manifest["domain"] == "momcozy_ble_pump"
    for key in ("name", "codeowners", "config_flow", "dependencies", "version"):
        assert manifest.get(key), f"missing {key}"
    assert "bluetooth" in manifest["dependencies"]


def test_manifest_bluetooth_matchers():
    manifest = json.loads((COMPONENT / "manifest.json").read_text())
    matchers = manifest["bluetooth"]
    assert any("af00" in m.get("service_uuid", "") for m in matchers)


def test_platform_files_exist():
    for name in (
        "__init__.py",
        "config_flow.py",
        "const.py",
        "coordinator.py",
        "protocol.py",
        "switch.py",
        "select.py",
        "number.py",
        "sensor.py",
        "event.py",
    ):
        assert (COMPONENT / name).is_file(), f"missing {name}"


def test_translations_cover_config_flow():
    flow = (COMPONENT / "config_flow.py").read_text()
    for lang in ("en", "fr"):
        data = json.loads((COMPONENT / "translations" / f"{lang}.json").read_text())
        assert "config" in data
        # every step id used in the flow has a translation
        for step in ("user",):
            assert step in data["config"]["step"]
        for abort in ("not_supported", "already_configured"):
            assert abort in data["config"]["abort"]


def test_const_matches_manifest():
    const = (COMPONENT / "const.py").read_text()
    assert "af00-0000-1000-8000-00805f9b34fb" in const


def test_coordinator_uses_supported_bleak_retry_connector_client():
    coordinator = (COMPONENT / "coordinator.py").read_text()
    assert "BleakClientWithServiceCache" in coordinator
    assert "BleakClientWithDeviceCache" not in coordinator


def test_connection_call_matches_bleak_retry_connector_api():
    tree = ast.parse((COMPONENT / "coordinator.py").read_text())
    call = next(
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "establish_connection"
    )
    assert [ast.unparse(argument) for argument in call.args] == [
        "BleakClientWithServiceCache",
        "ble_device",
        "self.address",
    ]


def test_entry_lifecycle_uses_current_home_assistant_apis():
    integration = (COMPONENT / "__init__.py").read_text()
    assert "async_forward_entry_setups(entry, PLATFORMS)" in integration
    assert "async_forward_platforms" not in integration
    assert "await coordinator.async_shutdown()" in integration


def test_coordinator_shutdown_is_awaitable():
    tree = ast.parse((COMPONENT / "coordinator.py").read_text())
    shutdown = next(
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.AsyncFunctionDef) and node.name == "async_shutdown"
    )
    assert any(
        isinstance(node, ast.Await)
        and isinstance(node.value, ast.Call)
        and isinstance(node.value.func, ast.Attribute)
        and node.value.func.attr == "async_shutdown"
        for node in ast.walk(shutdown)
    )


def test_sensor_avoids_removed_version_device_class():
    sensor = (COMPONENT / "sensor.py").read_text()
    assert "SensorDeviceClass.VERSION" not in sensor
