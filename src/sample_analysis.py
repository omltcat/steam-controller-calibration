"""Statistics shared by the command-line and GUI calibration workflows."""
import math
import statistics

from .protocol import AXES

# Processed stick outputs are signed 16-bit values; +32767 is full deflection.
FULL_SCALE = 32767
STICKS = (('left', 'left_x', 'left_y'), ('right', 'right_x', 'right_y'))


def summarize(values):
    """Summarize one list of processed controller samples for each stick axis."""
    if any(not values[axis] for axis in AXES):
        raise RuntimeError('No supported stick reports arrived from the controller')
    return {axis: dict(minimum=min(items), maximum=max(items),
                       median=statistics.median(items),
                       peak_to_peak=max(items) - min(items), samples=len(items))
            for axis, items in values.items()}


def drift_report(values):
    """Resting offset and noise per stick, as a percentage of full deflection.

    The offset is the distance from (0, 0) to the median resting point, which is
    what a game sees before its own deadzone. Noise is half the larger
    peak-to-peak spread of the two axes.
    """
    summary = summarize(values)
    report = {}
    for stick, x_axis, y_axis in STICKS:
        center_x, center_y = summary[x_axis]['median'], summary[y_axis]['median']
        spread = max(summary[x_axis]['peak_to_peak'], summary[y_axis]['peak_to_peak'])
        report[stick] = dict(
            center_x=center_x, center_y=center_y,
            offset_percent=round(math.hypot(center_x, center_y) * 100 / FULL_SCALE, 2),
            noise_percent=round(spread * 50 / FULL_SCALE, 2),
            samples=summary[x_axis]['samples'])
    return report
