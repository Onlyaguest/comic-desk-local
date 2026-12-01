"""脱敏预览的数据入口：只读项目内显式登记文件，不探测技能或账号。"""
import copy
import json
import re
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from desk import indexdb
from desk.paths import DATA, ROOT

REGISTRY = DATA / 'fusion/desktop.local.json'
EXPORTS = DATA / 'fusion/exports'
LIMIT = 2_000_000
NOTICE = '仅展示已登记的本机结果；未接入总结、Roam 或 GitHub 执行工具。'


def read_registry():
    demo = indexdb.config().get('demo', True)
    path = ROOT / 'samples/fusion-desktop.json' if demo else REGISTRY
    try:
        if path.is_symlink() or path.stat().st_size > LIMIT:
            raise ValueError('登记文件无效')
        if not path.resolve().is_relative_to(ROOT.resolve()):
            raise ValueError('登记文件越界')
        data = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(data, dict):
            raise ValueError('登记文件格式无效')
        return copy.deepcopy(data), demo
    except FileNotFoundError:
        return {}, demo


def millis(value):
    return int(value) if isinstance(value, (int, float)) and value >= 0 else 0


def text(value, limit=2000):
    return str(value or '')[:limit]


def snapshot():
    source, demo = read_registry()
    inbox = source.get('inbox', {})
    if not isinstance(inbox, dict) or not isinstance(inbox.get('cards', []), list):
        raise ValueError('收件格格式无效')
    now = int(time.time() * 1000)
    checked = now if demo else millis(inbox.get('checkedAt'))
    built = now if demo else millis(inbox.get('sourceBuiltAt'))
    cards = []
    for row in inbox.get('cards', [])[:500]:
        if not isinstance(row, dict) or not row.get('id'):
            continue
        card = {k: text(row.get(k)) for k in ('id', 'title', 'kind', 'text', 'since', 'due', 'version')}
        card['canStamp'] = False
        cards.append(card)
    return {'cards': cards, 'demo': demo, 'checkedAt': checked, 'sourceBuiltAt': built,
            'stale': not checked or now - checked > 1800000,
            'sourceStale': not built or now - built > 1800000,
            'reviews': {}, 'error': '', 'notice': '只读登记卡；本预览不盖章或回流。'}


def refresh():
    return snapshot()


def summaries():
    source, demo = read_registry()
    rows = source.get('summaries', [])
    if not isinstance(rows, list):
        raise ValueError('总结登记格式无效')
    result = []
    for row in rows[:1000]:
        if not isinstance(row, dict) or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', str(row.get('id', ''))):
            continue
        try:
            day = datetime.strptime(row.get('date', ''), '%Y-%m-%d').date().isoformat()
        except (ValueError, TypeError):
            continue
        if demo:
            day = (datetime.now(timezone(timedelta(hours=8))) - timedelta(days=1)).date().isoformat()
        item = {k: text(row.get(k)) for k in ('id', 'title', 'platform', 'trigger', 'sessionId', 'file')}
        item.update(date=day, finishedAt=row.get('finishedAt'))
        result.append(item)
    return sorted(result, key=lambda x: (x['date'], x['id']))


def status(kind='summary', day=None):
    source, demo = read_registry()
    result = {'kind': kind, 'state': 'idle', 'ok': True, 'demo': demo,
              'canRun': False, 'notice': NOTICE}
    if kind == 'github':
        shelf = source.get('github', {})
        if not isinstance(shelf, dict) or not isinstance(shelf.get('rows', []), list):
            raise ValueError('学习书架格式无效')
        rows = [{k: text(row.get(k)) for k in ('name', 'summary', 'note')} for row in shelf.get('rows', [])[:500] if isinstance(row, dict)]
        return {**result, 'state': 'done', 'repos': [{'name': r['name']} for r in rows], 'rows': rows,
                'summary': '离线样例书架' if demo else '已登记书架快照（本页未联网检查）',
                'checkedAt': int(time.time()*1000) if demo else millis(shelf.get('checkedAt'))}
    if kind != 'summary':
        raise ValueError('没有此入口')
    rows = [row for row in summaries() if day is None or row['date'] == day]
    if rows:
        row = rows[-1]
        try:
            artifact(row['id'])
        except ValueError:
            return {**result, 'state': 'failed', 'error': '已登记总结文件不可读，请核对导出文件。'}
        return {**result, 'state': 'done', 'path': row['file'], 'finishedAt': row['finishedAt'],
                'fileUrl': '/api/desk/skills/summary/file?id=' + row['id'],
                'writesRoam': False, 'cursorAdvanced': False}
    return result


def artifact(key):
    source, demo = read_registry()
    rows = summaries()
    row = next((r for r in rows if r['id'] == key), None)
    if not row:
        raise ValueError('总结未登记')
    root = (ROOT / 'samples' if demo else EXPORTS).resolve()
    rel = Path(row['file'])
    if rel.is_absolute() or '..' in rel.parts or rel.suffix != '.md':
        raise ValueError('总结路径无效')
    path = (root / rel).resolve()
    if not path.is_relative_to(root) or not root.is_relative_to(ROOT.resolve()):
        raise ValueError('总结路径越界')
    if not path.is_file() or path.stat().st_size > LIMIT:
        raise ValueError('总结文件尚未导出')
    return path


def backfill():
    result = {}
    today = datetime.now(timezone(timedelta(hours=8))).date().isoformat()
    for row in summaries():
        if row['date'] > today:
            continue
        group = result.setdefault(row['date'], {'sessions': [], 'folders': ['显式登记总结'], 'sourceCount': 0})
        group['sourceCount'] += 1
        item = {k: row[k] for k in ('title', 'platform', 'trigger', 'sessionId')}
        item['url'] = ''
        if not any(x['sessionId'] == item['sessionId'] and x['title'] == item['title'] for x in group['sessions']):
            group['sessions'].append(item)
    return result
