import unittest
from types import SimpleNamespace
from map_view import hud_geometry, hud_marker, project_robot

class HudTests(unittest.TestCase):
    def test_bottom_right_and_ratio(self):
        x,y,w,h = hud_geometry((100,40,1000,600),(400,200),.25)
        self.assertEqual((w,h),(250,125))
        self.assertEqual((x+w,y+h),(1085,625))
    def test_portrait_height_cap(self):
        x,y,w,h = hud_geometry((0,0,1280,600),(100,500),.55)
        self.assertLessEqual(h,312)
        self.assertAlmostEqual(w/h,.2,delta=.01)
    def test_step_and_window_resize(self):
        sizes=[hud_geometry((0,0,1280,600),(400,200),i/100)[2] for i in range(15,56,5)]
        self.assertEqual(sizes,sorted(sizes))
        self.assertGreater(sizes[-1],sizes[0])
        self.assertLess(hud_geometry((0,0,640,300),(400,200),.25)[2],sizes[-1])
    def test_tiny_video(self):
        self.assertIsNone(hud_geometry((0,0,0,20),(200,100),.25))
        self.assertIsNone(hud_geometry((0,0,10,10),(200,100),.25))
    def test_crop_translation(self):
        self.assertEqual(hud_marker((150,100),(100,50,200,100),(500,300,100,50)),(525,325,5))
        self.assertIsNone(hud_marker((10,20),(100,50,200,100),(500,300,100,50)))
        self.assertIsNone(hud_marker(None,(0,0,100,100),(0,0,10,10)))
    def test_marker_radius_bounds(self):
        self.assertEqual(hud_marker((50,50),(0,0,100,100),(0,0,30,30))[2],5)
        self.assertEqual(hud_marker((50,50),(0,0,100,100),(0,0,600,600))[2],12)
    def test_native_transform(self):
        point = SimpleNamespace(x=14,y=25)
        dims = SimpleNamespace(to_img=lambda pos:SimpleNamespace(rotated=lambda d:point))
        data = SimpleNamespace(image=SimpleNamespace(is_empty=False,dimensions=dims,data=SimpleNamespace(size=(100,100))),vacuum_position=object())
        self.assertEqual(project_robot(data),(14.,25.))
        point.x=101
        self.assertIsNone(project_robot(data))
        point.x=float('nan')
        self.assertIsNone(project_robot(data))
    def test_missing_map_pose(self):
        self.assertIsNone(project_robot(None))
        self.assertIsNone(project_robot(SimpleNamespace(image=SimpleNamespace(is_empty=True))))
