"""
Button remapping for Redragon M602KS mouse.

Supports remapping 7 buttons to 14 different actions including:
- Standard mouse clicks
- Media controls
- DPI adjustments
- RGB toggle
"""

from .device import BUTTON_COMMAND, _get_current_state, _initialize_device, _write_report, initialize


# Framing bytes in the original M602KS button write packet.
BUTTON_WRITE_FLAG = 0x50
BUTTON_TRAILER_OFFSET = 96
BUTTON_TRAILER = 0xa5

# Button name to payload offset mapping
BUTTON_OFFSETS = {
    'left_click': 8,
    'right_click': 12,
    'middle_click': 16,
    'back': 20,
    'forward': 24,
    'dpi_plus': 28,
    'dpi_minus': 32,
}

# Action name to 4-byte payload mapping
ACTIONS = {
    'left_click': (17, 1, 0, 0),
    'right_click': (17, 2, 0, 0),
    'back': (17, 8, 0, 0),
    'forward': (17, 16, 0, 0),
    'middle_click': (17, 4, 0, 0),
    'three_click': (49, 1, 50, 3),
    'disable': (80, 1, 0, 0),
    'rgb_toggle': (80, 2, 0, 0),
    'dpi_plus': (65, 1, 0, 0),
    'dpi_minus': (65, 2, 0, 0),
    'dpi_loop': (65, 0, 0, 0),
    'play_pause': (34, 8, 0, 0),
    'next_track': (34, 1, 0, 0),
    'previous_track': (34, 2, 0, 0),
}


def get_button_assignments(vendor_id: int, product_id: int) -> dict[str, str]:
    """Decode the current receiver report, retaining unfamiliar action codes."""
    with initialize(vendor_id, product_id, BUTTON_COMMAND) as device:
        report = _get_current_state(device, BUTTON_COMMAND)
    names = {bytes(code): name for name, code in ACTIONS.items()}
    assignments = {}
    for button, offset in BUTTON_OFFSETS.items():
        code = bytes(report[offset:offset + 4])
        assignments[button] = names.get(code, f"unknown ({code.hex(' ')})")
    return assignments


def set_button(vendor_id: int, product_id: int, button: str, action: str) -> None:
    """
    Assigns an action to a button and writes it to the mouse.
    
    Args:
        vendor_id: USB vendor ID (0x258a)
        product_id: USB product ID (0x002f)
        button: Button name (e.g. 'left_click', 'dpi_plus')
        action: Action name (e.g. 'right_click', 'disable')
        
    Raises:
        ValueError: If button or action name is invalid
    """
    if button not in BUTTON_OFFSETS:
        raise ValueError(f"Unknown button: {button}. Valid: {list(BUTTON_OFFSETS.keys())}")
    if action not in ACTIONS:
        raise ValueError(f"Unknown action: {action}. Valid: {list(ACTIONS.keys())}")

    offset = BUTTON_OFFSETS[button]
    mapping = bytes(ACTIONS[action])
    with initialize(vendor_id, product_id, BUTTON_COMMAND) as device:
        report = _get_current_state(device, BUTTON_COMMAND)
        report[offset:offset + 4] = mapping
        if report[BUTTON_TRAILER_OFFSET] not in (0, BUTTON_TRAILER):
            raise OSError("Unexpected button report trailer; check the receiver layout")
        report[3] = BUTTON_WRITE_FLAG
        report[BUTTON_TRAILER_OFFSET] = BUTTON_TRAILER
        _write_report(device, report)

        _initialize_device(device, BUTTON_COMMAND)
        actual = _get_current_state(device, BUTTON_COMMAND)
        if actual[offset:offset + 4] != mapping:
            raise OSError(f"Receiver did not confirm the new mapping for {button}")
