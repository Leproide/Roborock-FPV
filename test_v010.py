import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from controls import CollisionFeed, fan_target
from collision_hud import draw_collision, rumble_contact
from fpv import parse_args


class DirectionTests(unittest.TestCase):
    def test_log_sequence_and_fade(self):
        f=CollisionFeed(None)
        for i,side in enumerate(('left','center','right')):
            now=10.+i*2
            raw=[0,0,0]; raw[i]=2
            f.ingest({'adbumper_status':raw},now)
            self.assertEqual(f.directional_alpha(now),{side:1.})
            self.assertEqual(f.take_hits(),{side})
            self.assertEqual(f.take_hits(),set())
            f.ingest({'adbumper_status':[0,0,0]},now+.3)
            self.assertAlmostEqual(f.directional_alpha(now+.5)[side],.5)
            self.assertEqual(f.directional_alpha(now+.75),{})
    def test_multiple_sides_and_repeated_contact(self):
        f=CollisionFeed(None)
        f.ingest({'adbumper_status':[2,0,2]},10)
        self.assertEqual(f.take_hits(),{'left','right'})
        f.ingest({'adbumper_status':[2,2,2]},10.2)
        self.assertEqual(f.take_hits(),{'center'})
        self.assertEqual(f.directional_alpha(10.3),{'left':1.,'center':1.,'right':1.})
        f.ingest({'adbumper_status':[0,0,0]},10.4)
        f.ingest({'adbumper_status':[2,0,0]},10.5)
        self.assertEqual(f.take_hits(),{'left'})
        f.clear_alerts()
        self.assertFalse(f.alert(10.5)); self.assertEqual(f.directional_alpha(10.5),{})
    def test_unknown_and_obstacle_separate(self):
        f=CollisionFeed(None)
        f.ingest({'adbumper_status':[0,0,0],'avoid_count':9},1)
        f.ingest({'adbumper_status':[0,0,0],'avoid_count':10},2)
        self.assertTrue(f.alert(2)); self.assertEqual(f.directional_alpha(2),{})
        self.assertGreater(f.obstacle_until,2); self.assertEqual(f.take_hits(),set())
        f.ingest({'adbumper_status':[1,0,0]},3)
        self.assertGreater(f.unknown_until,3); self.assertEqual(f.directional_alpha(3),{})
        f.ingest({'adbumper_status':[2,0]},4)
        self.assertGreater(f.unknown_until,4); self.assertEqual(f.directional_alpha(4),{})
    def test_draw_overlay_left_and_right(self):
        f=CollisionFeed(None); f.ingest({'adbumper_status':[2,0,2]},1)
        pg=Mock(); screen=Mock(); font=Mock()
        rect=SimpleNamespace(width=200,height=100,size=(200,100),topleft=(12,15),x=12,y=15)
        draw_collision(pg,screen,rect,f,1,font)
        coords=[c.args[-2:] for c in pg.draw.line.call_args_list]
        self.assertIn(((0,0),(0,99)),coords)
        self.assertIn(((199,0),(199,99)),coords)
        self.assertNotIn(((0,0),(199,0)),coords)
        self.assertEqual(screen.blit.call_count,2)
    def test_center_overlay(self):
        f=CollisionFeed(None); f.ingest({'adbumper_status':[0,2,0]},1)
        pg=Mock(); screen=Mock(); font=Mock()
        rect=SimpleNamespace(width=200,height=100,size=(200,100),topleft=(0,0),x=0,y=0)
        draw_collision(pg,screen,rect,f,1,font)
        self.assertEqual(pg.draw.line.call_args_list[0].args[-2:],((0,0),(199,0)))
    def test_rumble_is_best_effort(self):
        j=Mock(); j.rumble.return_value=True
        self.assertFalse(rumble_contact(j,set())); j.rumble.assert_not_called()
        self.assertTrue(rumble_contact(j,{'left'})); j.rumble.assert_called_once_with(.45,.7,180)
        j.rumble.side_effect=RuntimeError('unsupported'); self.assertFalse(rumble_contact(j,{'center'}))
        self.assertFalse(rumble_contact(None,{'right'}))
    def test_fan_cli_default_and_opt_out(self):
        self.assertTrue(parse_args(['drive','--live-map']).experimental_suction)
        self.assertTrue(parse_args(['drive','--experimental-suction']).experimental_suction)
        self.assertFalse(parse_args(['drive','--no-experimental-suction']).experimental_suction)
        self.assertEqual(fan_target(102,'up'),103)
        self.assertEqual(fan_target(102,'boost'),108)
        self.assertIsNone(fan_target(105,'boost'))
