"""Read-only map polling and presentation; no navigation or map modification."""
import asyncio
import contextlib
import io
import math
import time


# V1 map_content uses MQTT even when standard commands use local TCP.
ACTIVE_INTERVAL = 5.0
IDLE_INTERVAL = 60.0


def map_activity(data, armed=False):
    if armed:
        return 'FPV'
    data = data or {}
    state = data.get('state')
    if state == 8:  # charging, verified on Edge 2
        return 'DOCKED'
    if data.get('in_cleaning') or data.get('in_returning') or state in (4, 5, 6, 7, 11, 15, 16, 17, 18, 26, 29, 6301, 6302, 6303, 6304, 6305, 6306, 6307, 6308, 6309, 6310):
        # A paused/error/sleeping robot may retain in_cleaning.
        if state not in (2, 10, 12):
            return 'ACTIVE'
    return 'IDLE' if state is not None else 'UNKNOWN'


class MapFeed:
    def __init__(self, trait, interval=ACTIVE_INTERVAL, timeout=12):
        self.trait = trait
        self.interval = interval
        self.timeout = timeout
        self.task = None
        self.last = None
        self.next = 0
        self.image = None
        self.pose = None
        self.robot_pixel = None
        self.error = None
        self.activity = 'ACTIVE'
        self.pending = True
        self.started = None
        self.completed = None
        self.changed = None
        self.errors = 0
        self.retry_after = 0
        self.request_ms = None

    @property
    def busy(self):
        return self.task is not None and not self.task.done()

    def set_activity(self, activity):
        if activity != self.activity:
            self.activity = activity
            self.pending = True  # one snapshot at every transition, including docking

    def tick(self, allowed=True, force=False):
        if force:
            self.pending = True
        if self.trait is None or not allowed or self.busy:
            return
        now = time.monotonic()
        if now < self.retry_after:
            return
        # Never let manual refresh or a state transition bypass the cloud floor.
        floor = self.interval
        if self.started is not None and now < self.started + floor:
            return
        if self.completed is not None and now < self.completed + 1:
            return
        interval = self.interval if self.activity in ('ACTIVE', 'FPV') else IDLE_INTERVAL
        due = self.started is None or now >= self.started + interval
        if self.pending or (self.activity != 'DOCKED' and due):
            self.pending = False
            self.task = asyncio.create_task(self.refresh())

    async def refresh(self):
        self.started = time.monotonic()
        try:
            await asyncio.wait_for(self.trait.refresh(), self.timeout)
            image = self.trait.image_content
            if not isinstance(image, bytes) or not image.startswith(b'\x89PNG\r\n\x1a\n'):
                raise ValueError('No PNG map')
            data = self.trait.map_data
            pos = getattr(data, 'vacuum_position', None)
            x, y = getattr(pos, 'x', None), getattr(pos, 'y', None)
            angle = getattr(pos, 'a', getattr(pos, 'angle', None))
            pose = (x, y, angle) if x is not None and y is not None else None
            if image != self.image or pose != self.pose:
                self.changed = time.monotonic()
                self.image = image
            self.pose = pose
            self.robot_pixel = project_robot(data)
            self.last = time.monotonic()
            self.error = None
            self.errors = 0
            self.retry_after = 0
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            self.error = type(exc).__name__
            self.errors += 1
            self.pending = True
            delay = min(300, 15 * 2 ** min(self.errors - 1, 5))
            self.retry_after = time.monotonic() + delay
        finally:
            self.completed = time.monotonic()
            self.request_ms = round((self.completed - self.started) * 1000)
            self.next = max(self.started + self.interval, self.completed + 1, self.retry_after)

    def status(self, paused=False):
        if self.trait is None:
            return 'Map unavailable on this device'
        now = time.monotonic()
        age = None if self.last is None else int(now - self.last)
        suffix = '' if age is None else f' | {age}s since fetch'
        if self.error:
            return f'Map error: {self.error} | retry {max(0,int(self.retry_after-now))}s' + suffix
        if self.busy:
            return 'Fetching map...' + suffix
        if paused:
            return 'Map polling paused' + suffix
        if age is None:
            return 'Waiting for map'
        mode = 'cached / docked' if self.activity == 'DOCKED' else f'{self.activity} / {self.interval:g}s' if self.activity in ('FPV','ACTIVE') else f'{self.activity} / {IDLE_INTERVAL:g}s'
        return f'Map snapshot | {mode}' + suffix

    async def close(self):
        if self.busy:
            self.task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self.task


def project_robot(data):
    """Use parser's own map-to-rendered-image transform; never guess coordinates."""
    try:
        image = data.image
        if image.is_empty or data.vacuum_position is None:
            return None
        point = image.dimensions.to_img(data.vacuum_position).rotated(image.dimensions)
        x, y = float(point.x), float(point.y)
        w, h = image.data.size
        if math.isfinite(x) and math.isfinite(y) and 0 <= x < w and 0 <= y < h:
            return (x, y)
    except (AttributeError, TypeError, ValueError, ArithmeticError):
        pass
    return None


def hud_geometry(video_rect, source_size, fraction):
    """Bottom-right fit inside actual video, preserving aspect ratio."""
    x, y, w, h = video_rect
    sw, sh = source_size
    if min(w, h, sw, sh) <= 0:
        return None
    margin = min(16, max(2, round(min(w, h) * .025)))
    # Leave space for age/legend; clamp to the visible video area.
    max_w = min(w-2*margin, max(1, round(w*max(.15,min(.55,fraction)))))
    max_h = min(round(h*.52), h-2*margin-22)
    if min(max_w, max_h) < 1:
        return None
    ratio = min(max_w/sw, max_h/sh)
    dw, dh = max(1, int(sw*ratio)), max(1, int(sh*ratio))
    return (x+w-margin-dw, y+h-margin-dh, dw, dh)


def hud_marker(pixel, crop, target):
    if pixel is None:
        return None
    x, y, w, h = crop
    tx, ty, tw, th = target
    px, py = pixel
    if min(w,h,tw,th) <= 0 or not (x <= px < x+w and y <= py < y+h):
        return None
    # Marker's ring is a visibility aid, not a physical robot footprint.
    cx = min(tx+tw-1, tx+int((px-x)*tw/w))
    cy = min(ty+th-1, ty+int((py-y)*th/h))
    radius = max(5, min(12, round(min(tw,th)*.035)))
    return cx, cy, radius


class MapPanel:
    def __init__(self):
        self.raw = None
        self.surface = None
        self.scaled = None
        self.size = None
        self.decode_error = False
        self.hud_source = None
        self.hud_crop = None
        self.hud_scaled = None
        self.hud_size = None

    def load(self, pg, feed):
        if feed.image is not None and feed.image is not self.raw:
            self.raw = feed.image
            try:
                self.surface = pg.image.load(io.BytesIO(self.raw), 'map.png').convert_alpha()
                self.decode_error = False
            except (pg.error, ValueError):
                self.surface = None
                self.decode_error = True
            self.scaled = None
            self.hud_scaled = None
            self.hud_source = None
            self.hud_crop = None
            if self.surface is not None:
                # Native transparent background from MapParserConfig; trim only alpha=0.
                bounds = self.surface.get_bounding_rect(min_alpha=1)
                if bounds.w and bounds.h:
                    self.hud_crop = tuple(bounds)
                    self.hud_source = self.surface.subsurface(bounds).copy()

    def draw_hud(self, pg, screen, font, video_rect, feed, fraction, paused=False):
        self.load(pg, feed)
        if self.hud_source is None:
            label = 'MAP | ' + ('decode error' if self.decode_error else 'waiting for map')
            rendered = font.render(label, True, (235,245,250), (18,25,30))
            old = screen.get_clip(); screen.set_clip(video_rect)
            try:
                screen.blit(rendered, rendered.get_rect(bottomright=(video_rect.right-8, video_rect.bottom-8)))
            finally: screen.set_clip(old)
            return
        geometry = hud_geometry(tuple(video_rect), self.hud_source.get_size(), fraction)
        if geometry is None:
            return
        rect = pg.Rect(geometry)
        if self.hud_scaled is None or self.hud_size != rect.size:
            self.hud_scaled = pg.transform.smoothscale(self.hud_source, rect.size)
            self.hud_scaled.set_alpha(215)
            self.hud_size = rect.size
        old = screen.get_clip(); screen.set_clip(video_rect)
        try:
            screen.blit(self.hud_scaled, rect)
            marker = hud_marker(getattr(feed, 'robot_pixel', None), self.hud_crop, geometry)
            if marker:
                cx,cy,r = marker
                # Preserve the actual rendered robot marker; outline for visibility only.
                pg.draw.circle(screen, (14,22,29), (cx,cy), r+2, 2)
                pg.draw.circle(screen, (122,255,190), (cx,cy), r, 2)
            age = '--' if feed.last is None else str(int(max(0,time.monotonic()-feed.last)))+'s'
            state = 'ERROR / cached' if feed.error else 'PAUSED' if paused else 'DOCKED' if feed.activity == 'DOCKED' else feed.activity
            text = font.render(f'MAP | {state} | {age}', True, (235,245,250))
            label_rect = text.get_rect(bottomright=(rect.right,rect.top-4))
            if label_rect.top < video_rect.top:
                label_rect.top = video_rect.top
            shadow = label_rect.inflate(10,4)
            pg.draw.rect(screen,(18,25,30),shadow,border_radius=4)
            screen.blit(text,label_rect)
        finally:
            screen.set_clip(old)

    def draw(self, pg, screen, font, rect, feed, paused=False):
        pg.draw.rect(screen, (24, 33, 43), rect, border_radius=8)
        self.load(pg, feed)
        header = 'MAP | F5 refresh'
        status = 'Map image decode failed' if self.decode_error else feed.status(paused)
        if feed.pose:
            x, y, angle = feed.pose
            pose = f'Position: {x}, {y}' + (f' | angle: {angle}' if angle is not None else '')
        else:
            pose = 'Position not supplied by robot'
        old_clip = screen.get_clip()
        screen.set_clip(rect)
        try:
            for i, line in enumerate((header, status, pose, 'Fetch: '+str(feed.request_ms)+' ms | change age: '+(str(int(time.monotonic()-feed.changed))+'s' if feed.changed is not None else '--'))):
                screen.blit(font.render(line, True, (215, 227, 239)), (rect.x+10, rect.y+8+i*22))
            area = pg.Rect(rect.x+8, rect.y+98, max(1,rect.w-16), max(1,rect.h-106))
            if self.surface and rect.h > 106:
                sw, sh = self.surface.get_size()
                ratio = min(area.w/sw, area.h/sh)
                size = max(1,int(sw*ratio)), max(1,int(sh*ratio))
                if self.scaled is None or size != self.size:
                    self.scaled = pg.transform.smoothscale(self.surface, size)
                    self.size = size
                screen.blit(self.scaled, self.scaled.get_rect(center=area.center))
        finally:
            screen.set_clip(old_clip)
