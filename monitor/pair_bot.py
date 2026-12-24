"""Pair a dedicated bot over SSH. Read credentials from stdin, never argv."""
import json
import os
import secrets
import sys
import tempfile
import time

if __package__:
    from .notify import CONFIG, api, send
else:
    from notify import CONFIG, api, send


def pair(token):
    bot = api(token, 'getMe')
    if api(token, 'getWebhookInfo')['url']:
        raise RuntimeError('Use a dedicated bot without a webhook')
    command = '/start ' + secrets.token_urlsafe(18)
    print(f'Send {command} privately to @{bot["username"]}', flush=True)
    deadline = time.monotonic() + 300
    offset = 0
    while time.monotonic() < deadline:
        for update in api(token, 'getUpdates', offset=offset, timeout=8):
            offset = update['update_id'] + 1
            message = update.get('message', {})
            chat = message.get('chat', {})
            if chat.get('type') == 'private' and message.get('text') == command:
                return chat['id']
    raise TimeoutError('Pairing expired')


def main():
    os.umask(0o077)
    settings = json.load(sys.stdin)
    token = settings['bot_token'].strip()
    chat_id = settings.get('chat_id')
    if chat_id is None:
        chat_id = pair(token)
    elif isinstance(chat_id, str) and chat_id.strip().isascii() and chat_id.strip().isdigit():
        chat_id = int(chat_id)
    credentials = dict(bot_token=token, chat_id=chat_id)
    send('连接测试', '监控通知已配对。', credentials)
    CONFIG.parent.mkdir(mode=0o700, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', dir=CONFIG.parent, delete=False) as file:
        json.dump(credentials, file)
    os.replace(file.name, CONFIG)
    print('Telegram delivery confirmed and configuration saved.')


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        sys.exit('Pairing failed: ' + type(exc).__name__)
