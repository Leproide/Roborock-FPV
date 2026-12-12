import unittest
from unittest.mock import patch
from types import SimpleNamespace
from vacuum_mode import prepare, detach_probe, vacuum_configured
from fpv import parse_args


def sample(**kw):
    return dict(dict(state=8, in_cleaning=0, in_returning=0, error_code=0,
                     sub_error_code=0, water_box_mode=200, fan_power=102, seq_type=0), **kw)


class FakeRobot:
    active=False
    def __init__(self, data=None, ignore_water=False, fail_stop=False):
        self.data=sample() if data is None else data
        self.calls=[]; self.ignore_water=ignore_water; self.fail_stop=fail_stop
    async def send(self,name,params=None):
        self.calls.append((name,params))
        if name=='get_status': return [self.data.copy()]
        if name=='set_water_box_custom_mode' and not self.ignore_water: self.data['water_box_mode']=params[0]
        if name=='set_custom_mode': self.data['fan_power']=params[0]
        if name=='app_start': self.data.update(state=5,in_cleaning=1)
        if name=='app_stop':
            if self.fail_stop: raise RuntimeError('stop failed')
            self.data.update(state=3,in_cleaning=0)
        return ['ok']


class VacuumTests(unittest.IsolatedAsyncioTestCase):
    async def test_preparation_dry_mode_no_movement(self):
        r=FakeRobot(sample(water_box_mode=225,fan_power=105))
        self.assertTrue(await prepare(r))
        self.assertIn(('set_water_box_custom_mode',[200]),r.calls)
        self.assertIn(('set_custom_mode',[102]),r.calls)
        self.assertNotIn(('app_start',None),r.calls)
    async def test_active_task_blocked(self):
        r=FakeRobot(sample(state=5,in_cleaning=1))
        self.assertFalse(await prepare(r))
        self.assertEqual(r.calls,[('get_status',None)])
    async def test_sequential_mode_blocked(self):
        r=FakeRobot(sample(seq_type=1))
        self.assertFalse(await prepare(r))
        self.assertEqual(r.calls,[('get_status',None)])
    async def test_detach_supervised(self):
        r=FakeRobot()
        with patch('vacuum_mode.recovery_update') as journal:
            self.assertTrue(await detach_probe(r,lambda:'\r'))
            self.assertEqual([x.kwargs for x in journal.call_args_list],[{'probe':True},{'probe':False}])
        self.assertEqual(r.calls[-1],('app_stop',None))
    async def test_abort(self):
        r=FakeRobot()
        self.assertFalse(await detach_probe(r,lambda:'q'))
        self.assertEqual(r.calls[-1],('app_stop',None))
    async def test_timeout(self):
        r=FakeRobot(); ticks=iter([0,61])
        self.assertFalse(await detach_probe(r,lambda:None,clock=lambda:next(ticks)))
        self.assertEqual(r.calls[-1],('app_stop',None))
    async def test_failed_stop_keeps_journal(self):
        r=FakeRobot(fail_stop=True)
        with patch('vacuum_mode.recovery_update') as journal:
            self.assertFalse(await detach_probe(r,lambda:'\r'))
            journal.assert_called_once_with(probe=True)
    async def test_detach_requires_dock(self):
        r=FakeRobot(sample(state=3))
        self.assertFalse(await detach_probe(r,lambda:'\r'))
        self.assertEqual(r.calls,[('get_status',None)])
    def test_fan_gate(self):
        self.assertTrue(vacuum_configured(sample()))
        for data in [sample(water_box_mode=225),sample(seq_type=1),sample(error_code=1),sample(fan_power=105),{}]:
            self.assertFalse(vacuum_configured(data))
    def test_cli(self):
        self.assertTrue(parse_args(['vacuum-only','--detach-mops']).detach_mops)
        self.assertTrue(parse_args(['drive','--vacuum-only']).vacuum_only)
