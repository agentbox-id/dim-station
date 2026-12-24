"""Sample host and DIM counters without retaining raw logs or identity data."""
import json
import os
from pathlib import Path
import subprocess
import time

if __package__:
    from .activity import bridge_activity
    from .settings import SETTINGS
else:
    from activity import bridge_activity
    from settings import SETTINGS

ROOT = Path('/var/lib/agentbox-usage')
STATION = SETTINGS['station']
SERVICES = [STATION, *SETTINGS['services']]


def docker(*args):
    return subprocess.check_output(['docker', *args], text=True, timeout=40,
                                   stderr=subprocess.DEVNULL)


def collect():
    now = int(time.time())
    start = now - 86400
    source = Path(__file__).with_name('activity.py').read_text()
    cmd = ['docker', 'logs', '--timestamps', '--since', str(start), '--until', str(now), STATION]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as logs:
        result = subprocess.run(['docker', 'exec', '-i', STATION, 'python', '-c', source,
                                 SETTINGS['redis_host']],
                                stdin=logs.stdout, capture_output=True, timeout=55, check=False)
        if logs.wait(timeout=5) or result.returncode:
            raise RuntimeError('Activity collection failed')
    metrics = json.loads(result.stdout)
    bridge = SETTINGS['bridge']
    if bridge and bridge in SERVICES:
        cmd[-1] = bridge
        with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, errors='replace') as logs:
            bridge_counts = bridge_activity(logs.stdout)
            if logs.wait(timeout=5) == 0:
                metrics.update(bridge_counts)
    if 'pending' not in metrics:
        raise RuntimeError('Incomplete sample')
    metrics['sample_utc'] = now
    metrics['window_start_utc'] = start
    metrics['load_1m'], metrics['load_5m'], metrics['load_15m'] = os.getloadavg()
    mem = Path('/proc/meminfo').read_text().splitlines()
    metrics['available_mib'] = int(next(line for line in mem if line.startswith('MemAvailable:')).split()[1]) // 1024
    disk = os.statvfs('/')
    metrics['disk_used_pct'] = round(100 * (1 - disk.f_bfree / disk.f_blocks), 1)
    metrics['services'] = {}
    for line in docker('inspect', '--format', '{{.Name}} {{.State.Status}} {{.RestartCount}} {{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}', *SERVICES).splitlines():
        name, status, restarts, health = line.split()
        metrics['services'][name[1:]] = dict(status=status, restarts=int(restarts), health=health)
    for line in docker('stats', '--no-stream', '--format', '{{.Name}} {{.CPUPerc}} {{.MemUsage}}', *SERVICES).splitlines():
        name, cpu, memory, *_ = line.split()
        metrics['services'][name].update(cpu_pct=float(cpu.rstrip('%')), memory=memory)
    return metrics


def save(metrics):
    ROOT.mkdir(mode=0o700, exist_ok=True)
    day = time.strftime('%Y-%m-%d', time.gmtime(metrics['sample_utc']))
    with (ROOT / (day + '.jsonl')).open('a') as output:
        output.write(json.dumps(metrics) + '\n')
    for path in ROOT.glob('????-??-??.jsonl'):
        if path.stat().st_mtime < time.time() - 90 * 86400:
            path.unlink()


if __name__ == '__main__':
    os.umask(0o077)
    data = collect()
    save(data)
    print(json.dumps(data))
