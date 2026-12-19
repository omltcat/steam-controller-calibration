"""Statistics shared by the command-line and GUI calibration workflows."""
import math
import statistics

from .protocol import AXES


def stick_offsets(summary):
    """Resting offset of each stick from its median position, in percent of full deflection."""
    def percent(x_axis, y_axis):
        distance = math.hypot(summary[x_axis]['median'], summary[y_axis]['median'])
        return round(distance * 100 / 32767, 2)
    return dict(left=percent('left_x', 'left_y'), right=percent('right_x', 'right_y'))


def summarize(values):
    """Summarize one list of processed controller samples for each stick axis."""
    if any(not values[axis] for axis in AXES):
        raise RuntimeError('No supported stick reports arrived from the controller')
    return {axis: dict(minimum=min(items), maximum=max(items),
                       median=statistics.median(items),
                       peak_to_peak=max(items) - min(items), samples=len(items))
            for axis, items in values.items()}
