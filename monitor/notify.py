"""Send aggregate reports and state changes from the station's local sampler."""
import io
import json
import os
import http.client
import re
import time
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path

if __package__:
    from . import report
    from .sample import ROOT, SERVICES, SETTINGS
else:
    import report
    from sample import ROOT, SERVICES, SETTINGS

CONFIG = Path('/etc/agentbox-usage/telegram.json')
LOCAL_ZONE = timezone(timedelta(minutes=SETTINGS['utc_offset_minutes']))


def latest():
    for path in sorted(ROOT.glob('????-??-??.jsonl'), reverse=True)[:2]:
        with path.open() as records:
            last = None
            for line in records:
                if line.endswith('\n'):
                    last = line
            if last:
                return json.loads(last)
    return None


def problems(sample, now):
    if not sample or now - sample['sample_utc'] > SETTINGS['stale_minutes'] * 60:
        return [f"采样中断超过 {SETTINGS['stale_minutes']} 分钟"]
    issues = []
    for name in SERVICES:
        service = sample['services'].get(name, {})
        if service.get('status') != 'running' or service.get('health') not in ('healthy', 'none'):
            issues.append(name + ' 异常')
    if not sample['aof_ok']:
        issues.append('Redis 持久化写入失败')
    if sample['redis_limit'] and sample['redis_bytes'] * 100 >= sample['redis_limit'] * SETTINGS['max_redis_pct']:
        issues.append(f"Redis 使用量达到上限的 {SETTINGS['max_redis_pct']}%")
    if sample['available_mib'] < SETTINGS['min_available_mib']:
        issues.append(f"可用内存低于 {SETTINGS['min_available_mib']} MiB")
    if sample['disk_used_pct'] >= SETTINGS['max_disk_pct']:
        issues.append(f"磁盘使用率达到 {SETTINGS['max_disk_pct']}%")
    return issues


def api(token, method, **payload):
    if not re.fullmatch(r'[0-9]+:[A-Za-z0-9_-]+', token):
        raise ValueError('Invalid Telegram token format')
    connection = http.client.HTTPSConnection('api.telegram.org', timeout=15)
    try:
        connection.request('POST', f'/bot{token}/{method}', json.dumps(payload),
                           {'Content-Type': 'application/json'})
        response = connection.getresponse()
        result = json.loads(response.read())
        if response.status != 200 or result.get('ok') is not True:
            raise RuntimeError(f'Telegram {method} failed ({response.status})')
        return result['result']
    finally:
        connection.close()


def send(subject, body, credentials=None):
    if credentials is None:
        credentials = json.loads(CONFIG.read_text())
    chat_id = credentials['chat_id']
    if type(chat_id) is not int or chat_id <= 0:
        raise ValueError('Expected a private chat ID')
    message = api(credentials['bot_token'], 'sendMessage', chat_id=chat_id,
                  text=f"{SETTINGS['label']} · {subject}\n\n{body}")
    if message['chat']['id'] != chat_id or message['chat']['type'] != 'private':
        raise RuntimeError('Unexpected Telegram destination')


def check(state, sample, now, deliver):
    issues = problems(sample, now)
    state['failures'] = state.get('failures', 0) + 1 if issues else 0
    if issues and state['failures'] >= SETTINGS['alert_checks'] and issues != state.get('alert'):
        deliver('告警', '\n'.join(issues))
        state['alert'] = issues
    elif not issues and state.get('alert'):
        deliver('恢复', '已恢复正常的检查项\n' + '\n'.join(state['alert']))
        state['alert'] = []
    local = datetime.fromtimestamp(now, LOCAL_ZONE)
    monday = local.date() - timedelta(days=local.weekday())
    if (local.isoweekday() == SETTINGS['weekly_day']
            and local.strftime('%H:%M') >= SETTINGS['weekly_time']
            and state.get('week') != str(monday)):
        summary = io.StringIO()
        with redirect_stdout(summary):
            report.report()
        deliver('每周摘要', '每日最后一次采样，时间为 UTC。登录和路由统计覆盖此前 24 小时。\n'
                '队列、内存、磁盘和负载为采样时的数值。\n\n' + summary.getvalue()
                + '\n当前异常\n' + ('\n'.join(issues) or '无'))
        state['week'] = str(monday)


def main():
    os.umask(0o077)
    path = ROOT / 'notify.json'
    state = json.loads(path.read_text()) if path.exists() else {}
    try:
        check(state, latest(), time.time(), send)
    finally:
        temp = path.with_suffix('.tmp')
        temp.write_text(json.dumps(state))
        temp.replace(path)


if __name__ == '__main__':
    main()
