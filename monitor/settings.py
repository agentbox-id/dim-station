"""Read operator settings at startup. Telegram credentials live separately."""
import json
import re
from pathlib import Path

CONFIG = Path('/etc/agentbox-usage/monitor.json')


def load(path=CONFIG):
    defaults = json.loads(Path(__file__).with_name('monitor.example.json').read_text())
    if path.exists():
        overrides = json.loads(path.read_text())
        if not isinstance(overrides, dict) or overrides.keys() - defaults.keys():
            raise ValueError('Expected known monitoring settings')
        defaults.update(overrides)
    for field in ('station', 'redis_host', 'label'):
        if not isinstance(defaults[field], str) or not defaults[field].strip():
            raise ValueError(field)
    services = defaults['services']
    if not isinstance(services, list):
        raise ValueError('services')
    names = [defaults['station'], *services]
    if any(not isinstance(name, str) or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]*', name)
           for name in names) or len(set(names)) != len(names):
        raise ValueError('Expected distinct Docker container names')
    for key, low, high in [('min_available_mib', 0, 2**31), ('max_disk_pct', 1, 100),
                           ('max_redis_pct', 1, 100), ('stale_minutes', 1, 1440),
                           ('alert_checks', 1, 288), ('weekly_day', 1, 7),
                           ('utc_offset_minutes', -720, 840)]:
        if type(defaults[key]) is not int or not low <= defaults[key] <= high:
            raise ValueError(key)
    if defaults['bridge'] is not None and not isinstance(defaults['bridge'], str):
        raise ValueError('bridge')
    for key in ('daily_time', 'weekly_time'):
        value = defaults[key]
        if key == 'daily_time' and value is None:
            continue
        if not isinstance(value, str) or not re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]', value):
            raise ValueError(key)
    return defaults


SETTINGS = load()
