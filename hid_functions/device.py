"""
Device initialization and access for Redragon M602KS mouse.

This module handles finding the correct HID interface and initializing
the device for configuration changes.
"""

import os
import fcntl
import time

from .constants import HIDIOCSFEATURE_8, HIDIOCGFEATURE_520, HIDIOCSFEATURE_520, REPORT_SIZE


LIGHTING_COMMAND = 0x21
BUTTON_COMMAND = 0x22


def initialize(vendor_id: int, product_id: int, command: int = LIGHTING_COMMAND):
    """
    Initializes the mouse and return a FileIO object representing the mouse device.
    
    Args:
        vendor_id: USB vendor ID (0x258a)
        product_id: USB product ID (0x002f)
        
    Returns:
        FileIO: Device file descriptor for HID communication
    """
    device = _build_device(vendor_id, product_id)
    try:
        # Keep selection, read and write together across concurrent CLI processes.
        fcntl.flock(device, fcntl.LOCK_EX)
        _initialize_device(device, command)
    except BaseException:
        device.close()
        raise
    return device


def _build_device(vendor_id: int, product_id: int):
    """
    Finds and opens the correct hidraw interface for lighting control.
    Scans /sys/class/hidraw/ and matches by vendor/product ID and interface 1 (input1).
    
    Args:
        vendor_id: The USB vendor ID of the mouse
        product_id: The USB product ID of the mouse
        
    Returns:
        FileIO: File descriptor for the HID device
        
    Raises:
        FileNotFoundError: If the device is not found
    """
    for name in os.listdir('/sys/class/hidraw/'):
        uevent_path = f'/sys/class/hidraw/{name}/device/uevent'
        try:
            with open(uevent_path, 'r') as f:
                content = f.read()
            if f'0000{vendor_id:04X}:0000{product_id:04X}' in content.upper() and 'input1' in content:
                fd = open(f'/dev/{name}', 'rb+', buffering=0)
                return fd
        except FileNotFoundError:
            continue
    raise FileNotFoundError('Device not found')


def _initialize_device(device, command: int = LIGHTING_COMMAND) -> None:
    """
    Sends the initialization command to put the device in a receptive state.
    Must be called before reading current state.
    
    Args:
        device: FileIO object representing the mouse
    """
    buf = bytearray(8)
    buf[0] = 0x05
    buf[1] = command
    if fcntl.ioctl(device, HIDIOCSFEATURE_8, buf) != len(buf):
        raise OSError("Incomplete HID command transfer")
    time.sleep(0.1)


def _get_current_state(device, command: int = LIGHTING_COMMAND) -> bytearray:
    """Read the entire report before changing any bytes in it."""
    buf = bytearray(REPORT_SIZE)
    buf[0] = 0x08
    count = fcntl.ioctl(device, HIDIOCGFEATURE_520, buf)
    if count != REPORT_SIZE:
        raise OSError(f"Incomplete HID configuration report ({count}/{REPORT_SIZE} bytes)")
    if buf[:2] != bytes((0x08, command)):
        raise OSError(f"Unexpected HID report header {buf[:2].hex()}")
    return buf


def _write_report(device, buf: bytearray) -> None:
    if len(buf) != REPORT_SIZE:
        raise ValueError(f"Expected a {REPORT_SIZE}-byte HID configuration report")
    count = fcntl.ioctl(device, HIDIOCSFEATURE_520, buf)
    if count != REPORT_SIZE:
        raise OSError(f"Incomplete HID configuration write ({count}/{REPORT_SIZE} bytes)")
