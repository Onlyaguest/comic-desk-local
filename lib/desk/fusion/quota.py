"""额度小标：读 CodexBar 命令行（codexbar usage --format json）给出的各家额度。

- 可选：找不到 CodexBar 就返回 installed=False，前端不显示、不报错。
- 只在开页和手动刷新时读一次，不轮询；结果不落盘。
- 不记账号：只留「哪一家、哪个窗口用了多少、几点重置」，邮箱、组织、登录方式一律丢掉。
- 样例模式默认不调外部 CLI，给 samples/codexbar-usage.json 里的虚构数据；
  sources.local.json 写 "codexbarEnabled": true 才在样例模式下也去读真的。
"""
import json, os, shutil, subprocess, threading, time
from datetime import datetime, timezone
from pathlib import Path
from desk.paths import ROOT

SAMPLE = ROOT / 'samples' / 'codexbar-usage.json'
TIMEOUT = 40          # CodexBar 部分家要走网页，慢的十几秒
MAX_OUT = 2 * 1024 * 1024
REUSE_S = 10          # 开页和点刷新几乎同时到时，共用同一次结果（只在内存里）
_LOCK = threading.Lock()
_LAST = {}

# brew --cask 只装 App，不自动把命令行放进 PATH；App 自带的那份也认
APP_CLI = ('/Applications/CodexBar.app/Contents/Helpers/CodexBarCLI',
           '~/Applications/CodexBar.app/Contents/Helpers/CodexBarCLI')
EXTRA_BIN = ('/opt/homebrew/bin/codexbar', '/usr/local/bin/codexbar')

NAMES = {'codex': 'Codex', 'claude': 'Claude', 'openai': 'OpenAI', 'cursor': 'Cursor', 'gemini': 'Gemini',
         'copilot': 'Copilot', 'kimi': 'Kimi', 'moonshot': 'Moonshot', 'zai': 'z.ai / GLM', 'minimax': 'MiniMax',
         'deepseek': 'DeepSeek', 'doubao': '豆包', 'qwen-cloud': '千问', 'alibaba-coding-plan': '阿里百炼',
         'alibaba-token-plan': '阿里百炼', 'openrouter': 'OpenRouter', 'factory': 'Factory', 'amp': 'Amp',
         'antigravity': 'Antigravity', 'kiro': 'Kiro', 'windsurf': 'Windsurf', 'opencode': 'OpenCode',
         'workbuddy': 'WorkBuddy', 'traecn': 'Trae', 'siliconflow': '硅基流动', 'stepfun': '阶跃星辰'}


def _settings():
    from desk import indexdb
    try:
        cfg = indexdb.config()
    except (OSError, ValueError):
        cfg = {}
    demo = bool(cfg.get('demo', True))
    enabled = cfg.get('codexbarEnabled')  # None=按模式（个人读真的、样例给演示）；False=两种模式都不显示
    return demo, enabled, str(cfg.get('codexbarCommand') or '')


def find_cli(explicit=''):
    """按顺序找：配置里写的路径 → PATH 里的 codexbar → Homebrew 常见位置 → CodexBar.app 自带的。"""
    if explicit:
        p = Path(os.path.expanduser(explicit))
        return str(p) if p.is_file() and os.access(p, os.X_OK) else None
    hit = shutil.which('codexbar')
    if hit:
        return hit
    for c in EXTRA_BIN + APP_CLI:
        p = Path(os.path.expanduser(c))
        if p.is_file() and os.access(p, os.X_OK):
            return str(p)
    return None


def _pct(v):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return max(0, min(100, round(float(v))))


def _window_label(minutes, fallback):
    if not isinstance(minutes, (int, float)) or isinstance(minutes, bool) or minutes <= 0:
        return fallback
    m = int(minutes)
    if m % 10080 == 0:
        return '本周' if m == 10080 else f'{m // 10080} 周'
    if m % 1440 == 0:
        return '今天' if m == 1440 else f'{m // 1440} 天'
    if m % 60 == 0:
        return f'{m // 60} 小时'
    return f'{m} 分钟'


def _iso(v):
    if not isinstance(v, str) or not v:
        return None
    try:
        dt = datetime.fromisoformat(v.replace('Z', '+00:00'))
    except ValueError:
        return None
    return dt.astimezone(timezone.utc).isoformat().replace('+00:00', 'Z')


def provider(row):
    """CodexBar 一家的输出 → 顶栏一行。只挑额度字段，账号信息不往下传。"""
    pid = str(row.get('provider') or 'unknown')[:40]
    out = {'id': pid, 'name': NAMES.get(pid, pid), 'windows': [], 'error': ''}
    err = row.get('error')
    if err:
        msg = err.get('message') if isinstance(err, dict) else err
        out['error'] = str(msg or '读不到')[:160]
    usage = row.get('usage') if isinstance(row.get('usage'), dict) else {}
    labels = row.get('rateWindowLabels') if isinstance(row.get('rateWindowLabels'), dict) else {}
    for key, fallback in (('primary', '当前'), ('secondary', '长周期'), ('tertiary', '其他')):
        w = usage.get(key)
        if not isinstance(w, dict):
            continue
        used = _pct(w.get('usedPercent'))
        if used is None:
            continue
        label = labels.get(key) if isinstance(labels.get(key), str) else ''
        out['windows'].append({'key': key, 'label': _window_label(w.get('windowMinutes'), label or fallback),
                               'used': used, 'left': 100 - used, 'resetsAt': _iso(w.get('resetsAt'))})
    credits = row.get('credits')
    if isinstance(credits, dict) and isinstance(credits.get('remaining'), (int, float)) and not isinstance(credits.get('remaining'), bool):
        out['credits'] = round(float(credits['remaining']), 2)
    out['updatedAt'] = _iso(usage.get('updatedAt'))
    if not out['error'] and not out['windows'] and 'credits' not in out:
        out['error'] = 'CodexBar 没给这家的额度数'
    return out


def parse(text):
    """CodexBar 的 JSON：多家时是数组，单家时可能是一个对象。坏输出返回 None。"""
    try:
        data = json.loads(text)
    except (TypeError, ValueError):
        return None
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        return None
    return [provider(r) for r in data if isinstance(r, dict)]


def _result(items, source, demo=False, note=''):
    ok = [x for x in items if x['windows'] or 'credits' in x]
    return {'ok': True, 'installed': True, 'demo': demo, 'source': source, 'note': note,
            'items': items, 'readable': len(ok), 'unreadable': len(items) - len(ok),
            'readAt': datetime.now(timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z')}


def run_cli(cli):
    """跑一次 codexbar usage。CodexBar 有一家失败就退出码非 0，但 stdout 仍是完整 JSON，照读。"""
    try:
        r = subprocess.run([cli, 'usage', '--format', 'json', '--no-color'], capture_output=True,
                           timeout=TIMEOUT, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return None, f'CodexBar {TIMEOUT} 秒没回'
    except OSError as e:
        return None, 'CodexBar 启动不了：' + str(e)[:80]
    items = parse(r.stdout[:MAX_OUT].decode('utf-8', errors='replace'))
    if items is None:
        return None, 'CodexBar 的输出不是能读的 JSON'
    return items, ''


def sample(now=None):
    """样例：重置时间按样例里「离 updatedAt 多久」平移到现在，演示时不会显示成已过期。"""
    try:
        raw = json.loads(SAMPLE.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return []
    now = now or datetime.now(timezone.utc)
    for row in raw if isinstance(raw, list) else []:
        usage = row.get('usage') if isinstance(row, dict) else None
        if not isinstance(usage, dict) or not _iso(usage.get('updatedAt')):
            continue
        base = datetime.fromisoformat(_iso(usage['updatedAt']).replace('Z', '+00:00'))
        for key in ('primary', 'secondary', 'tertiary'):
            w = usage.get(key)
            if isinstance(w, dict) and _iso(w.get('resetsAt')):
                at = datetime.fromisoformat(_iso(w['resetsAt']).replace('Z', '+00:00'))
                w['resetsAt'] = (now + (at - base)).isoformat(timespec='seconds').replace('+00:00', 'Z')
        usage['updatedAt'] = now.isoformat(timespec='seconds').replace('+00:00', 'Z')
    return parse(json.dumps(raw)) or []


def summary():
    demo, enabled, explicit = _settings()
    if enabled is False:
        return {'ok': True, 'installed': False, 'items': []}
    if not enabled and demo:
        items = sample()
        if items:
            return _result(items, 'sample', demo=True, note='样例数据，不对应真实账号')
        return {'ok': True, 'installed': False, 'items': []}
    cli = find_cli(explicit)
    if not cli:
        return {'ok': True, 'installed': False, 'items': []}
    with _LOCK:  # 开页和点刷新撞在一起时只跑一个，后到的直接用刚读到的
        last = _LAST.get(cli)
        if last and time.monotonic() - last[0] < REUSE_S:
            return last[1]
        items, err = run_cli(cli)
        out = {**_result([], 'codexbar'), 'error': err} if items is None else _result(items, 'codexbar')
        _LAST.clear(); _LAST[cli] = (time.monotonic(), out)
    return out
