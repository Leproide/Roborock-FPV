"""RC scheduling; no queued nonzero commands, no session restart on speed changes."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Move:
    velocity: float
    omega: float
    duration: int
    reason: str


class MotionPolicy:
    MODES = ('rebase', 'short', 'legacy')
    CHANGE = .018  # 15% of the existing 0.12 m/s limit

    def __init__(self, mode='rebase'):
        if mode not in self.MODES:
            raise ValueError('Unknown motion policy')
        self.mode = mode
        self.reset()

    def reset(self):
        self.last = (0., 0.)
        self.anchor = 0.
        self.next_at = 0.
        self.hold_until = 0.

    def plan(self, now, v, w):
        """Plan one RPC from current input. Call only when RC and safety permit."""
        v, w = round(v, 3), round(w, 3)
        duration = 120 if self.mode == 'short' else 250
        moving = self.last != (0., 0.)
        if (v, w) == (0., 0.):
            return Move(0., 0., duration, 'neutral') if moving else None
        if now < self.hold_until:
            return None
        if self.mode == 'rebase' and moving:
            # Compare against the start of this motion epoch, not the last update.
            # Small incremental changes must accumulate rather than evade detection.
            reversed_direction = self.last[0] * v < 0 or self.anchor * v < 0
            translation_edge = (self.last[0] == 0) != (v == 0)
            if reversed_direction or translation_edge or abs(v - self.anchor) >= self.CHANGE:
                return Move(0., 0., duration, 'rebase')
        if now < self.next_at:
            return None
        return Move(v, w, duration, 'drive')

    def acknowledged(self, cmd, now):
        """Update only after an ACK. A failed RPC must trigger existing disarm logic."""
        if self.last == (0., 0.) and (cmd.velocity, cmd.omega) != (0., 0.):
            self.anchor = cmd.velocity
        self.last = (cmd.velocity, cmd.omega)
        self.next_at = now + (.120 if self.mode == 'short' else .150)
        if cmd.reason == 'rebase':
            # Let the previous bounded movement expire even if the neutral RPC
            # is ignored by a latching firmware. Never queue a future movement.
            self.hold_until = now + .250
        elif cmd.reason == 'neutral':
            self.anchor = 0.
