"""Optional arm-only command shaping, before all existing motion and grasp guards."""
import math

MODES = ('off', 'lowpass', 'slew', 'boundary')

class CommandShape:
    def __init__(self, mode='off'):
        if mode not in MODES:
            raise ValueError(mode)
        self.mode = mode
        self.previous = self.time = self.origin = self.transition = self.anchor = None

    def apply(self, target, now, origin):
        if self.mode == 'off':
            return target.copy()
        if self.time is None or now <= self.time:
            self.previous, self.time, self.origin = target.copy(), now, origin
            self.transition = None
            return target.copy()
        dt = now - self.time
        result = target.copy()
        if self.mode == 'boundary' and origin != self.origin:
            self.transition, self.anchor = now, self.previous.copy()
        for j in range(5):
            delta = target[j] - self.previous[j]
            if self.mode == 'lowpass':
                result[j] = self.previous[j] + (-math.expm1(-dt / .040)) * delta
            elif self.mode == 'slew':
                result[j] = self.previous[j] + max(-90*dt, min(90*dt, delta))
            elif self.transition is not None:
                u = min(1., (now-self.transition)/.12)
                result[j] = self.anchor[j] + u * (target[j]-self.anchor[j])
        self.time, self.previous, self.origin = now, result.copy(), origin
        return result
