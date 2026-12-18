import subprocess
import ctypes
import screen_brightness_control as sbc
from ctypes import cast, POINTER
from comtypes import CLSCTX_ALL
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume


def _get_volume_interface():
    devices = AudioUtilities.GetSpeakers()
    if hasattr(devices, "EndpointVolume"):
        return devices.EndpointVolume
    interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
    return cast(interface, POINTER(IAudioEndpointVolume))


def get_volume() -> int:
    return int(round(_get_volume_interface().GetMasterVolumeLevelScalar() * 100))


def set_volume(percent: int) -> str:
    percent = max(0, min(100, int(percent)))
    _get_volume_interface().SetMasterVolumeLevelScalar(percent / 100.0, None)
    return f"Volume set to {percent} percent."


def change_volume(delta: int) -> str:
    return set_volume(get_volume() + delta)


def get_brightness() -> int:
    levels = sbc.get_brightness()
    return int(levels[0]) if isinstance(levels, list) and levels else 50


def set_brightness(percent: int) -> str:
    percent = max(0, min(100, int(percent)))
    sbc.set_brightness(percent)
    return f"Brightness set to {percent} percent."


def change_brightness(delta: int) -> str:
    return set_brightness(get_brightness() + delta)


def set_wifi_state(enable: bool) -> str:
    state = "enabled" if enable else "disabled"
    res = subprocess.run(
        f'netsh interface set interface name="Wi-Fi" admin={state}',
        shell=True,
        capture_output=True,
        text=True,
    )
    if res.returncode == 0:
        return f"Wi-Fi {state}."
    return "Could not toggle Wi-Fi. Run VS Code as Administrator for adapter toggle."


def connect_wifi(network_name: str) -> str:
    subprocess.run('netsh interface set interface name="Wi-Fi" admin=enabled', shell=True, capture_output=True)
    res = subprocess.run(["netsh", "wlan", "connect", f"name={network_name}"], capture_output=True, text=True)
    if res.returncode == 0:
        return f"Connecting to Wi-Fi network {network_name}."
    return f"Failed to connect to {network_name}. Make sure it is a saved Wi-Fi profile."


def set_bluetooth_state(enable: bool) -> str:
    state = "On" if enable else "Off"
    ps_script = f"""
    Add-Type -AssemblyName System.Runtime.WindowsRuntime
    $asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {{ $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' }})[0]
    Function Await($WinRtTask, $ResultType) {{
        $asTask = $asTaskGeneric.MakeGenericMethod($ResultType)
        $netTask = $asTask.Invoke($null, @($WinRtTask))
        $netTask.Wait(-1) | Out-Null
        $netTask.Result
    }}
    [Windows.Devices.Radios.Radio,Windows.System.Devices,ContentType=WindowsRuntime] | Out-Null
    [Windows.Devices.Radios.RadioAccessStatus,Windows.System.Devices,ContentType=WindowsRuntime] | Out-Null
    Await ([Windows.Devices.Radios.Radio]::RequestAccessAsync()) ([Windows.Devices.Radios.RadioAccessStatus]) | Out-Null
    $radios = Await ([Windows.Devices.Radios.Radio]::GetRadiosAsync()) ([System.Collections.Generic.IReadOnlyList[Windows.Devices.Radios.Radio]])
    $bt = $radios | Where-Object {{ $_.Kind -eq 'Bluetooth' }}
    if ($bt) {{ Await ($bt.SetStateAsync('{state}')) ([Windows.Devices.Radios.RadioAccessStatus]) | Out-Null; Write-Output "Bluetooth turned {state}." }}
    """
    res = subprocess.run(["powershell", "-NoProfile", "-Command", ps_script], capture_output=True, text=True)
    return res.stdout.strip() or f"Bluetooth toggle attempted ({state})."


def open_bluetooth_settings() -> str:
    subprocess.Popen("start ms-settings:bluetooth", shell=True)
    return "Opened Bluetooth settings."


def shutdown_pc() -> str:
    subprocess.run(["shutdown", "/s", "/t", "3"], check=False)
    return "Shutting down in 3 seconds."


def restart_pc() -> str:
    subprocess.run(["shutdown", "/r", "/t", "3"], check=False)
    return "Restarting in 3 seconds."


def lock_pc() -> str:
    ctypes.windll.user32.LockWorkStation()
    return "PC locked."

