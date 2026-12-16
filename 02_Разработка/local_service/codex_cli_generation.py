"""Run a selected solution package through the local ChatGPT-authenticated Codex CLI."""
import json
import os
import subprocess
import tempfile
from pathlib import Path

NAME = 'Codex CLI · ChatGPT'
TIMEOUT_SECONDS = 100


def executable(config):
    settings = config.get('codexCli', {})
    if not settings.get('enabled'):
        return None
    path = Path(settings.get('executable', ''))
    return path if path.is_absolute() and path.is_file() and os.access(path, os.X_OK) else None


def run(payload, path):
    # Codex uses its saved login. API keys and the service environment stay out of the child process.
    env = {name: os.environ[name] for name in ('HOME', 'USER', 'LOGNAME', 'PATH', 'LANG', 'LC_ALL', 'CODEX_HOME')
           if name in os.environ}
    options = ['--ignore-user-config', '-c', 'forced_login_method="chatgpt"']
    with tempfile.TemporaryDirectory(prefix='orchestra-codex-') as directory:
        work = Path(directory)
        schema = work / 'response-schema.json'
        response = work / 'response.json'
        schema.write_text(json.dumps(payload['text']['format']['schema'], ensure_ascii=False))
        prompt = payload['instructions'] + '\n\nДанные пакета (JSON):\n' + payload['input']
        command = [str(path), '-a', 'never', 'exec', *options, '--ephemeral', '--sandbox', 'read-only',
                   '--disable', 'shell_tool', '--disable', 'apps', '--disable', 'plugins', '-c', 'web_search="disabled"',
                   '--skip-git-repo-check', '--output-schema', str(schema), '-o', str(response), '--json', '-']
        try:
            login = subprocess.run([str(path), '-c', 'forced_login_method="chatgpt"', 'login', 'status'], cwd=work, env=env,
                                   capture_output=True, text=True, timeout=8)
            if login.returncode or 'logged in using chatgpt' not in (login.stdout + login.stderr).casefold():
                raise ValueError('Codex CLI: требуется вход через ChatGPT на этом Маке.')
            job = subprocess.run(command, input=prompt, cwd=work, env=env,
                                 capture_output=True, text=True, timeout=TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            raise ValueError('Codex CLI не ответил вовремя. Автоматического повтора не было.') from None
        except OSError:
            raise ValueError('Codex CLI не удалось запустить.') from None
        if job.returncode:
            error = (job.stdout + job.stderr).casefold()
            if any(marker in error for marker in ('usage limit', 'rate limit', 'usage_limit', 'rate_limit')):
                raise ValueError('Codex CLI: достигнут лимит использования ChatGPT. Проверьте доступную квоту.')
            raise ValueError('Codex CLI не завершил запрос. Результат можно исследовать в ручном режиме; повтор не запущен.')
        usage = {}
        for line in job.stdout.splitlines():
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if event.get('type') == 'turn.completed':
                usage = event.get('usage', {})
        if not response.is_file() or response.stat().st_size > 2000000:
            raise ValueError('Codex CLI не вернул готовый ответ допустимого размера.')
        return {'status': 'completed', 'usage': usage, 'output': [{'type': 'message', 'content': [
            {'type': 'output_text', 'text': response.read_text()}
        ]}]}
