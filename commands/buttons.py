"""
Button command handler for Redragon M602KS Linux Control CLI.

This module handles button remapping display and configuration.
"""

from hid_functions import PRODUCT_ID, VENDOR_ID, set_button
from hid_functions.buttons import get_button_assignments


# Available actions with descriptions
AVAILABLE_ACTIONS = {
    "left_click": "Standard left mouse button",
    "right_click": "Standard right mouse button",
    "middle_click": "Standard middle mouse button",
    "back": "Browser back button",
    "forward": "Browser forward button",
    "three_click": "Simulates three rapid clicks",
    "disable": "Disables the button",
    "rgb_toggle": "Toggles RGB lighting on/off",
    "dpi_plus": "Increases DPI sensitivity",
    "dpi_minus": "Decreases DPI sensitivity",
    "dpi_loop": "Cycles through DPI presets",
    "play_pause": "Media play/pause control",
    "next_track": "Skip to next media track",
    "previous_track": "Skip to previous media track"
}


def handle_buttons(args):
    """
    Main handler for buttons command.
    Routes to set handler or display handler based on subcommand.

    Args:
        args: Parsed command-line arguments from argparse

    Returns:
        int: Exit code (0 for success)
    """
    # Check if this is a 'set' subcommand
    if hasattr(args, 'buttons_subcommand') and args.buttons_subcommand == 'set':
        return handle_button_set(args.button, args.action)
    else:
        # Default: display button info
        display_button_info()
        return 0


def handle_button_set(button: str, action: str) -> int:
    """
    Validates button and action names, then configures button.

    Args:
        button: Button name to configure
        action: Action to assign to the button

    Returns:
        int: Exit code (0 for success)

    Raises:
        ValueError: If button or action name is invalid
    """
    set_button(VENDOR_ID, PRODUCT_ID, button, action)
    print(f"✓ {button} button set to: {action}")

    return 0


def display_button_info() -> None:
    """
    Displays current button assignments and available actions.

    Formats output with current assignments followed by available actions.
    """
    assignments = get_button_assignments(VENDOR_ID, PRODUCT_ID)
    print("Current Button Assignments:")
    for button, action in assignments.items():
        print(f"  {button:<15} → {action}")

    print("\nAvailable Actions:")
    # Display all available actions with descriptions
    for action, description in AVAILABLE_ACTIONS.items():
        print(f"  {action:<18} {description}")
