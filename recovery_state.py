"""Atomic per-run intent journal; contains no login data or PIN."""
import json
import os
from pathlib import Path

ENV = 'ROBOROCK_FPV_JOURNAL'
FLAGS = ('rc', 'camera', 'probe')


def read(path):
    p = Path(path)
    if not p.exists():
        return {'device': None, **dict.fromkeys(FLAGS, False)}
    data = json.loads(p.read_text(encoding='utf-8'))
    if not isinstance(data, dict) or any(type(data.get(k)) is not bool for k in FLAGS):
        raise ValueError('Invalid recovery journal')
    if any(data[k] for k in FLAGS) and not isinstance(data.get('device'), str):
        raise ValueError('Missing recovery device')
    return data


def update(device=None, **flags):
    target = os.environ.get(ENV)
    if not target:
        return
    p = Path(target)
    data = read(p)
    if device is not None:
        if data['device'] != device and any(data[k] for k in FLAGS):
            raise RuntimeError('Cannot change device with active recovery intents')
        data['device'] = device
    if not data['device'] and any(flags.values()):
        raise RuntimeError('Recovery requires selected device')
    for key, value in flags.items():
        if key not in FLAGS or type(value) is not bool:
            raise ValueError('Invalid recovery flag')
        data[key] = value
    temp = p.with_suffix('.tmp')
    with temp.open('w', encoding='utf-8') as f:
        json.dump(data, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temp, p)


def pending(path):
    data = read(path)
    return any(data[k] for k in FLAGS)
