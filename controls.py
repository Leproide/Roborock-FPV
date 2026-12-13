"""Controller edges and read-only collision telemetry for Qrevo Edge 2."""
import asyncio
import contextlib
import json
from pathlib import Path
import os
import time


def map_width(width, fraction):
    return min(max(1, width-1), max(1,int(width*max(.15,min(.55,fraction)))))


class HoldAction:
    def __init__(self, seconds=2):
        self.seconds=seconds
        self.reset()
    def reset(self):
        self.start=None
        self.latched=True # require an observed release before any action
    def update(self, pressed, now, allowed=True):
        if not pressed:
            self.start=None; self.latched=False
        elif not allowed:
            self.start=None; self.latched=True
        elif not self.latched:
            if self.start is None: self.start=now
            if now-self.start >= self.seconds:
                self.latched=True; self.start=None
                return True
        return False
    def progress(self, now):
        return 0 if self.start is None else min(1,(now-self.start)/self.seconds)


class DockHold(HoldAction):
    """Leading edge stop, one dock at 3s, one empty upgrade at 6s."""
    def reset(self):
        super().reset()
        self.docked = self.emptied = False

    def update(self, pressed, now, allowed=True):
        if not pressed:
            self.reset()
            self.latched = False
            return False, False, False
        if not allowed:
            self.reset()
            return False, False, False
        if self.latched:
            return False, False, False
        started = self.start is None
        if started:
            self.start = now
        elapsed = now-self.start
        dock = elapsed >= self.seconds and not self.docked
        empty = elapsed >= self.seconds*2 and not self.emptied
        self.docked |= dock
        self.emptied |= empty
        return started, dock, empty

    def progress(self, now):
        return 0 if self.start is None else min(1,(now-self.start)/(2*self.seconds))

    def prompt(self, now):
        if self.start is None: return ''
        elapsed = now-self.start
        if self.emptied: return '6s hold reached'
        if self.docked: return f'3s hold reached | keep holding {max(0,self.seconds*2-elapsed):.1f}s to empty'
        return f'Stopped | hold {max(0,self.seconds-elapsed):.1f}s to dock / {max(0,self.seconds*2-elapsed):.1f}s to empty'


class TouchInput:
    def __init__(self):
        self.path=Path(os.environ.get('LOCALAPPDATA', str(Path.home())))/'RoborockFPV'/'controls.json'
        self.learn=False
        try:
            self.bindings=json.loads(self.path.read_text())
            if not isinstance(self.bindings,dict): self.bindings={}
        except (OSError,ValueError): self.bindings={}
        self.reset()
    def reset(self):
        self.previous=True
        self.learn=False
    def bind(self,guid,index):
        self.bindings[guid]=index
        self.learn=False
        self.previous=True
        try:
            self.path.parent.mkdir(parents=True,exist_ok=True)
            self.path.write_text(json.dumps(self.bindings))
        except OSError: print('Touch binding cannot be saved; active for this run.')
    def edge(self, standard, alternate, raw):
        pressed=standard or alternate
        if raw is not None:
            try:
                index=self.bindings.get(raw.get_guid())
                if isinstance(index,int) and 0<=index<raw.get_numbuttons(): pressed=pressed or bool(raw.get_button(index))
            except Exception: pass
        edge=pressed and not self.previous and not self.learn
        self.previous=pressed
        return edge


def local_available(robot):
    # The public property indicates LAN availability, not proof of per-RPC routing.
    return getattr(getattr(robot, 'device', None), 'is_local_connected', False) is True


def status_interval(activity, armed=False, local=False, diagnostic=False):
    if armed:
        return .25 if local else 1.
    if diagnostic:
        return .5 if local else 2.
    if activity == 'ACTIVE':
        return 5. if local else 10.
    return 15. if local else 30.


def status_dict(result):
    if isinstance(result,list) and len(result)==1: result=result[0]
    return result if isinstance(result,dict) else {}


class CollisionFeed:
    def __init__(self, robot):
        self.robot=robot; self.task=None; self.next=0; self.last=None
        self.until=0; self.label=''; self.raw=None; self.error=None
        self.avoid=None
        self.data=None; self.data_at=None; self.data_started=None; self.failures=0; self.last_interval=None
        self.completed=None; self.poll_mode=None
        self.contacts=set(); self.hit_at={}; self.new_hits=set()
        self.obstacle_until=0.; self.unknown_until=0.
    @property
    def busy(self):
        return self.task is not None and not self.task.done()
    def tick(self, allowed=True, armed=True, local=False, diagnostic=False, priority=False):
        from map_view import map_activity
        activity=map_activity(self.current_data(),armed)
        interval=2. if priority and local else 3. if priority else status_interval(activity,armed,local,diagnostic)
        now=time.monotonic()
        mode=(armed,local,diagnostic,interval)
        if mode != self.poll_mode:
            self.poll_mode=mode
            trace=getattr(self.robot,'trace',None)
            if trace is not None:
                trace.record('poll_policy', armed=armed, local_available=local,
                             diagnostic=diagnostic, interval_s=interval)
        if not self.failures and self.last_interval is not None and interval!=self.last_interval:
            # Recompute after a mode/network change, including slower cloud fallback.
            self.next=now if self.completed is None else self.completed+interval
        self.last_interval=interval
        if self.robot and allowed and now>=self.next and not self.busy:
            self.task=asyncio.create_task(self.refresh(armed or diagnostic,interval))
        elif not (armed or diagnostic) and not self.busy:
            self.avoid=None
    def current_data(self):
        if self.data_at is None or time.monotonic()-self.data_at>90:
            return None
        return self.data
    async def refresh(self, armed=True, interval=1):
        try:
            started=time.monotonic()
            data=status_dict(await self.robot.send('get_status',timeout=1 if armed else 3))
            if not data or 'state' not in data: raise ValueError('No robot status')
            self.data=data; self.data_at=time.monotonic(); self.data_started=started
            if armed: self.ingest(data,self.data_at)
            self.error=None; self.failures=0
        except asyncio.CancelledError: raise
        except Exception as e:
            self.error=type(e).__name__; self.failures+=1
        finally:
            delay=min(300,15*2**min(self.failures-1,5)) if self.failures else interval
            self.completed=time.monotonic()
            # A request already in flight can finish after a cadence change.
            self.next=self.completed+(delay if self.failures else (self.last_interval or interval))
    def ingest(self,data,now):
        raw=data.get('adbumper_status')
        count=data.get('avoid_count')
        self.raw=raw if isinstance(raw,list) and all(type(x) is int for x in raw) else None
        self.last=now if self.raw is not None or type(count) is int else None
        # Edge 2: confirmed in a physical L/C/R test, only code 2 is mapped.
        valid=self.raw is not None and len(self.raw)==3
        contacts={side for side,value in zip(('left','center','right'),self.raw) if value==2} if valid else set()
        self.new_hits.update(contacts-self.contacts)
        self.contacts=contacts
        for side in contacts: self.hit_at[side]=now
        if self.raw is not None and (not valid or any(x not in (0,2) for x in self.raw)) and any(self.raw):
            self.unknown_until=now+.75
        if type(count) is int and self.avoid is not None and count>self.avoid:
            self.obstacle_until=now+.75
        self.avoid=count if type(count) is int else None
        self.until=max([self.unknown_until,self.obstacle_until]+[t+.75 for t in self.hit_at.values()])
        if contacts: self.label='BUMPER: '+', '.join(side.upper() for side in ('left','center','right') if side in contacts)
        elif now<self.unknown_until: self.label='BUMPER SIGNAL (direction unknown)'
        elif now<self.obstacle_until: self.label='OBSTACLE COUNTER INCREASED (not confirmed impact)'
    def alert(self,now): return now<self.until
    def directional_alpha(self,now):
        # Full intensity for 250 ms, then linear fade to zero at 750 ms.
        return {side:max(0.,min(1.,(.75-(now-t))/.5)) for side,t in self.hit_at.items() if now<t+.75}
    def take_hits(self):
        hits=self.new_hits.copy(); self.new_hits.clear(); return hits
    def clear_alerts(self):
        self.contacts.clear(); self.hit_at.clear(); self.new_hits.clear()
        self.until=self.unknown_until=self.obstacle_until=0.; self.label=''
    def status(self):
        if self.error: return 'Collision telemetry unavailable: '+self.error
        if self.last is None: return 'Collision telemetry: waiting (experimental)'
        return f'Bumper: {self.raw} | avoid_count: {self.avoid} | {int(max(0,time.monotonic()-self.last))}s old'
    async def close(self):
        if self.task and not self.task.done():
            self.task.cancel()
            with contextlib.suppress(asyncio.CancelledError): await self.task

# SDL GameController triggers are unsigned 0..32767, unlike stick axes.
MAP_STEPS = tuple(i / 100 for i in range(15, 56, 5))
FAN_LEVELS = (101, 102, 103, 104, 108)
FAN_NAMES = dict(zip(FAN_LEVELS, ('Quiet', 'Balanced', 'Turbo', 'Max', 'Max+')))


def throttle(raw):
    value = max(0., min(1., raw / 32767.))
    return max(0., (value - .04) / .96)


def axis(x):
    return 0.0 if abs(x) < 0.18 else max(-1., min(1., x))


def drive_axes(x, forward, reverse, max_v, max_w):
    """Independent proportional translation and yaw; conflicting triggers stop."""
    f, r = throttle(forward), throttle(reverse)
    if f > 0 and r > 0:
        return 0., 0.
    return (f-r) * max_v, -axis(x / 32767.) * max_w


def controls_neutral(x, forward, reverse):
    return axis(x / 32767.) == 0 and throttle(forward) == 0 and throttle(reverse) == 0


def map_step(fraction, direction=0):
    index = min(range(len(MAP_STEPS)), key=lambda i: abs(MAP_STEPS[i]-fraction))
    return MAP_STEPS[max(0, min(len(MAP_STEPS)-1, index+direction))]


def fan_target(current, action):
    # Do not silently leave mop-only / custom / unknown presets.
    if current not in FAN_LEVELS: return None
    if action == 'boost': return FAN_LEVELS[-1]
    if action not in ('up','down'): return None
    index = FAN_LEVELS.index(current) + (1 if action == 'up' else -1)
    return FAN_LEVELS[max(0,min(len(FAN_LEVELS)-1,index))]


class ButtonEdges:
    def __init__(self): self.reset()
    def reset(self): self.previous = (True, True, True, True, True)
    def update(self, *buttons):
        edges = tuple(b and not p for b,p in zip(buttons,self.previous))
        self.previous = buttons
        return edges


def stop_policy(safe, explicit_stop, toggle_off, auto_task):
    """Safety loss disarms manual RC; only an explicit operator stop cancels autonomous work."""
    return (not safe or explicit_stop or toggle_off, bool(explicit_stop and auto_task))
