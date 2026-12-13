"""One-shot dock emptying, based on fresh robot telemetry (not map position)."""

DOCKED = 8
EMPTYING = 22
DOCK_TIMEOUT = 600.
EMPTY_TIMEOUT = 120.


def docked(data):
    return (data.get('state') == DOCKED and data.get('error_code') == 0
            and not data.get('in_returning') and not data.get('in_cleaning')
            and data.get('dust_collection_status', 0) == 0)


class DustCycle:
    def __init__(self):
        self.reset()

    def reset(self):
        self.phase = 'idle'
        self.since = self.deadline = 0.
        self.note = ''
        self.may_be_emptying = False

    @property
    def pending(self):
        return self.phase in ('waiting', 'requested', 'running')

    def queue(self, now):
        if self.pending or self.may_be_emptying:
            return False
        self.phase = 'waiting'
        self.since = now
        self.deadline = now + DOCK_TIMEOUT
        self.note = 'DOCK + EMPTY: waiting for confirmed docking'
        return True

    def fail(self, note):
        self.phase = 'failed'
        self.note = note

    def observe(self, now, data, started, received):
        """Return True exactly once to authorize the emptying RPC."""
        if not self.pending:
            return False
        if now >= self.deadline:
            self.fail('EMPTY: timeout; check robot/app (no automatic retry)')
            return False
        if (not data or started is None or received is None
                or started < self.since or now-received > 5):
            return False
        if data.get('error_code') not in (0, None) or data.get('state') == 12:
            self.fail('EMPTY: robot error; check official app')
            return False
        state = data.get('state')
        if state == EMPTYING:
            if self.phase != 'running':
                self.phase = 'running'
                self.may_be_emptying = True
                self.deadline = now + EMPTY_TIMEOUT
                self.note = 'EMPTYING DUSTBIN (confirmed)'
            return False
        if not docked(data):
            return False
        if self.phase == 'waiting':
            # Set intent before the RPC; a lost reply must never cause a retry.
            self.phase = 'requested'
            self.since = now
            self.deadline = now + EMPTY_TIMEOUT
            self.may_be_emptying = True
            self.note = 'EMPTY: requested; awaiting confirmation'
            return True
        if self.phase == 'running':
            self.phase = 'complete'
            self.may_be_emptying = False
            self.note = 'EMPTYING COMPLETE (charging again)'
        return False
