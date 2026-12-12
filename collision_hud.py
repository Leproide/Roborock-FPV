"""Directional collision overlay and optional SDL joystick feedback."""


def draw_collision(pg, screen, rect, feed, now, font):
    if rect.width < 2 or rect.height < 2:
        return
    sides = feed.directional_alpha(now)
    unknown = now < feed.unknown_until
    obstacle = now < feed.obstacle_until
    if not sides and not unknown and not obstacle:
        return
    # Draw once, after the minimap, directly inside the actual video rectangle.
    layer = pg.Surface(rect.size, pg.SRCALPHA)
    w, h = rect.size
    depth = max(1, min(80, int(min(w,h)*.15)))
    for side, strength in sides.items():
        for i in range(depth):
            alpha = int(210*strength*(1-i/depth)**2)
            if alpha <= 0:
                break
            if side == 'left':
                coords = ((i,0),(i,h-1))
            elif side == 'right':
                coords = ((w-1-i,0),(w-1-i,h-1))
            else:
                coords = ((0,i),(w-1,i))
            pg.draw.line(layer,(255,20,20,alpha),*coords)
    screen.blit(layer,rect.topleft)
    if unknown:
        pg.draw.rect(screen,(242,49,49),rect,width=min(4,w,h))
    if sides:
        label = 'BUMPER: '+', '.join(s.upper() for s in ('left','center','right') if s in sides)
        color = (255,100,100)
    elif unknown:
        label = 'BUMPER: UNKNOWN SIGNAL'
        color = (255,100,100)
    else:
        label = 'OBSTACLE DETECTED (not impact)'
        color = (255,190,75)
    screen.blit(font.render(label,True,color,(30,12,12)),(rect.x+12,rect.y+12))


def rumble_contact(joystick, hits):
    """Best effort; unsupported SDL/driver must not interrupt RC control."""
    if not hits or joystick is None:
        return False
    try:
        return bool(joystick.rumble(.45,.7,180))
    except Exception:
        return False
