"""
Battery monitoring for Redragon M602KS mouse.

Reads battery level via HID feature reports when in wireless mode.
"""

import time


def get_battery(vendor_id: int, product_id: int) -> int | None:
    """
    Returns an integer indicating the battery life.

    Args:
        vendor_id: USB vendor ID (0x258a)
        product_id: USB product ID (0x002f)

    Returns:
        int | None: Battery percentage (0-100) or None if unable to read
    """
    try:
        import hid
    except ImportError as error:
        raise RuntimeError("Battery monitoring requires the Python hid package and the "
                           "native HIDAPI library. See Installation in README.md.") from error

    for interface in hid.enumerate(vendor_id, product_id):
        try:
            with hid.Device(path=interface['path']) as device:
                device.send_feature_report(bytes([0x05, 0x90, 0, 0, 0, 0, 0, 0]))
                time.sleep(0.15)
                response = device.get_feature_report(0x05, 8)
            if len(response) >= 4 and response[:3] == bytes((0x05, 0x90, 0x11)) and response[3] <= 100:
                return response[3]
        except (hid.HIDException, OSError):
            # Some enumerated interfaces do not implement the battery report.
            continue
    return None
