"""晨间桌签：只从本机快照读数；刷新经既有只读入口，不运行总结模型。"""
import copy
import fcntl
import json
import os
import re
import tempfile
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from . import bounded_sync, bridge, session_board
from . import portable as inbox
from . import portable as summary_job
from desk.paths import DATA, ROOT

HERE = DATA / 'fusion'
PREFERENCES = HERE / 'refresh-preferences.json'
SHANGHAI = ZoneInfo('Asia/Shanghai')
LOCK = threading.Lock()
JOB = {'state': 'idle', 'steps': []}
SERVICE_CACHE = (0, False)


def preferences():
    try:
        value = json.loads(PREFERENCES.read_text())
        return {'enabled': value.get('enabled', True) is not False,
                'updatedAt': value.get('updatedAt')}
    except (OSError, ValueError, AttributeError):
        return {'enabled': True, 'updatedAt': None}


def set_preferences(body):
    raise ValueError('分发包未接入自动刷新；请手动更新已开启的来源')


def schedule():
    # 分发包不安装或探测作者机器的系统服务。
    return {'enabled': False, 'time': '', 'configured': False, 'loaded': False,
            'available': False, 'last': {}}


def due_date(value):
    """只接受完整明确日期；不从正文中的月份或往届日期推测截止日。"""
    try:
        return datetime.strptime(str(value).strip(), '%Y-%m-%d').date()
    except ValueError:
        return None


def snapshot(now=None):
    now = now or datetime.now(SHANGHAI)
    source = session_board.snapshot(days=7)
    mail = inbox.snapshot()
    board = source.get('board') or {}
    cards = board.get('cards', [])
    day = now.date()
    yesterday = day - timedelta(days=1)
    start = datetime.combine(yesterday, datetime.min.time(), SHANGHAI).timestamp() * 1000
    end = datetime.combine(day, datetime.min.time(), SHANGHAI).timestamp() * 1000
    activities = [c for c in cards if start <= (c.get('updatedAt') or 0) < end]
    activities.sort(key=lambda c: c.get('updatedAt') or 0, reverse=True)
    today = [c for c in board.get('today', []) if not c.get('done')]
    today.sort(key=lambda c: (c.get('date') or '', c.get('at') or 0), reverse=True)
    waiting = []
    for card in mail.get('cards', []):
        rs = [r for r in mail.get('reviews', {}).values()
              if r.get('cardId') == card['id'] and r.get('version') == card.get('version')]
        if rs:
            continue
        waiting.append(card)
    waiting.sort(key=lambda c: (c.get('since') or ''), reverse=True)
    deadlines = []
    for card in waiting:
        date = due_date(card.get('due'))
        if date is not None:
            deadlines.append({'id': card['id'], 'title': card['title'], 'due': date.isoformat(),
                              'days': (date - day).days, 'kind': card.get('kind')})
    grouped = {}
    for deadline in deadlines:
        key = (deadline['title'], deadline['due'])
        if key in grouped:
            grouped[key]['count'] += 1
        else:
            grouped[key] = {**deadline, 'count': 1}
    deadlines = sorted(grouped.values(), key=lambda c: c['days'])
    projects = []
    for project in board.get('projects', []):
        if project['id'].startswith('session-project:'):
            continue
        items = [c for c in cards if c.get('project') == project['id'] and c.get('state') != 'done']
        if items:
            projects.append({'id': project['id'], 'title': project['name'].removeprefix('主线 · '),
                             'total': len(items), 'waiting': sum(c.get('state') in ('wait', 'me') for c in items),
                             'doing': sum(c.get('state') == 'ai' for c in items)})
    # 首屏只取字段，完整材料仍在既有收件格与纸卡详情中。
    pick = lambda c, keys: {k: c.get(k) for k in keys}
    fresh = source.get('freshness', [])
    fresh.append({'id': 'inbox', 'label': '等我收件格', 'checkedAt': mail.get('checkedAt'),
                  'stale': bool(mail.get('stale') or mail.get('sourceStale') or mail.get('error')),
                  'sourceBuiltAt': mail.get('sourceBuiltAt'), 'error': mail.get('error') or
                  ('上游等待清单仍是旧源' if mail.get('sourceStale') else '')})
    try:
        summary = summary_job.status(day=yesterday.isoformat())
    except (ValueError, OSError):
        summary = {'state': 'unavailable', 'error': '昨日总结状态暂不可读'}
    return {'demo': source.get('demo', True), 'date': day.isoformat(), 'readAt': int(now.timestamp() * 1000),
            'today': [pick(c, ('title', 'next', 'card', 'date', 'carried')) for c in today[:3]],
            'waiting': [pick(c, ('id', 'title', 'kind', 'text', 'since', 'canStamp')) for c in waiting[:3]],
            'waitingCount': len(waiting), 'deadlines': deadlines[:8], 'projects': projects,
            'yesterday': {'date': yesterday.isoformat(), 'count': len(activities),
                          'cards': [pick(c, ('id', 'title', 'sourceLabel', 'state')) for c in activities[:3]],
                          'summary': summary}, 'freshness': fresh, 'schedule': schedule(),
            'boardCheckedAt': source.get('checkedAt'), 'inboxSourceBuiltAt': mail.get('sourceBuiltAt')}


def refresh_status():
    with LOCK:
        return copy.deepcopy(JOB)


def start_refresh():
    with LOCK:
        if JOB['state'] == 'running':
            return copy.deepcopy(JOB)
        JOB.clear()
        JOB.update(state='running', startedAt=int(time.time() * 1000),
                   steps=[{'id': key, 'label': label, 'state': 'pending'} for key, label in
                          [('index', '本机会话与 Cohub'), ('space', '已登记空间快照'), ('inbox', '等我收件格')]])
        thread = threading.Thread(target=_refresh, daemon=True)
        thread.start()
        return copy.deepcopy(JOB)


def _refresh():
    functions = [bounded_sync.run, bridge.refresh, inbox.refresh]
    for index, fn in enumerate(functions):
        with LOCK:
            JOB['steps'][index]['state'] = 'running'
        try:
            result = fn()
            if result.get('ok') is False or result.get('error'):
                raise RuntimeError(result.get('error') or '来源暂不可用，保留旧快照')
            step = {'state': 'done', 'finishedAt': int(time.time() * 1000)}
        except Exception as error:
            step = {'state': 'failed', 'error': str(error)[:240], 'finishedAt': int(time.time() * 1000)}
        with LOCK:
            JOB['steps'][index].update(step)
    with LOCK:
        JOB.update(state='partial' if any(s['state'] == 'failed' for s in JOB['steps']) else 'done',
                   finishedAt=int(time.time() * 1000))


# 累积手账只在本机留存。readAt 是读取时钟，不参与“同内容”比较。
JOURNAL = HERE / 'journal'
SUMMARY_LOGS = HERE / 'registered-summaries'
JOURNAL_START = '1970-01-01'
BACKFILL_CACHE = {}
BACKFILL_LOCK = threading.Lock()


def today_value():
    return datetime.now(SHANGHAI).date().isoformat()


def journal_date(value, month=False):
    pattern = r'[0-9]{4}-[0-9]{2}' if month else r'[0-9]{4}-[0-9]{2}-[0-9]{2}'
    if not isinstance(value, str) or not re.fullmatch(pattern, value):
        raise ValueError('日期格式无效')
    try:
        datetime.strptime(value + '-01' if month else value, '%Y-%m-%d')
    except ValueError:
        raise ValueError('日期不存在') from None
    if value > today_value()[:7 if month else 10]:
        raise ValueError('不能查看未来的手账')
    return value


def save_journal(payload):
    day = payload.get('date')
    if day != today_value() or day < JOURNAL_START:
        raise ValueError('只允许存今天的桌签')
    if JOURNAL.is_symlink() or not JOURNAL.resolve().is_relative_to(ROOT.resolve()):
        raise ValueError('手账目录不能是符号链接')
    content = copy.deepcopy(payload)
    content.pop('schedule', None)
    JOURNAL.mkdir(parents=True, exist_ok=True)
    with (JOURNAL / '.write.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        target = JOURNAL / (day + '.json')
        if target.is_symlink():
            raise ValueError('手账文件不能是符号链接')
        try:
            old = json.loads(target.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            old = {}
        now = int(time.time() * 1000)
        stable = lambda x: {k: v for k, v in x.items() if k != 'readAt'}
        if stable(old.get('payload', {})) == stable(content) and 0 <= now - old.get('frozenAt', 0) < 600000:
            return old
        value = {'version': 1, 'date': day, 'firstSavedAt': old.get('firstSavedAt', now),
                 'frozenAt': now, 'payload': content}
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(mode='w', dir=JOURNAL, prefix='.page-', suffix='.tmp',
                                             encoding='utf-8', delete=False) as handle:
                temp_path = Path(handle.name)
                json.dump(value, handle, ensure_ascii=False)
                handle.flush()
                os.fsync(handle.fileno())
            # 获取快照或排队期间跨零点，绝不再改昨天的页。
            if day != today_value():
                raise ValueError('已跨日，不再更新旧页')
            os.replace(temp_path, target)
        finally:
            if temp_path and temp_path.exists():
                temp_path.unlink()
        return value


def today_snapshot():
    value = snapshot()
    try:
        save_journal(value)
    except (OSError, ValueError) as error:
        value['journalError'] = '今天的手账未存下：' + str(error)[:160]
    return value


def parse_summary(text, folder):
    def field(name):
        match = re.search(r'^\s*[-*]?\s*' + name + r'\s*[：:]\s*(.+)$', text, re.M | re.I)
        return match.group(1).strip() if match else ''
    h1 = re.search(r'^#\s+(.+)$', text, re.M)
    if not h1:
        return None
    title = h1.group(1).strip()
    title = re.sub(r'\s*[·｜|]?\s*(?:\d{4}-\d{2}-\d{2}\s*)?Session Summary\s*$', '', title, flags=re.I)
    title = re.sub(r'\s*[·｜|]?\s*\d{1,2}月\d{1,2}日会话总结\s*$', '', title).strip()
    window = field('本次处理窗口')
    start = re.match(r'(\d{4}-\d{2}-\d{2})', window)
    if window and not start:
        return None
    day = start.group(1) if start else folder
    try:
        journal_date(day)
    except ValueError:
        return None
    link = re.search(r'\[[^\]]*\]\(([^)]+)\)', field('Session'))
    return day, {'title': title, 'platform': field('平台'), 'trigger': field('触发'),
                 'url': link.group(1) if link else '', 'sessionId': field('Session ID').strip('` ')}


def backfill():
    # 只读用户显式登记的数据，不遍历 HOME 或全局日志。
    return inbox.backfill()


def journal_records():
    pages = {}
    for p in JOURNAL.glob('????-??-??.json'):
        try:
            if p.is_symlink():
                continue
            day = journal_date(p.stem)
            value = json.loads(p.read_text(encoding='utf-8'))
            if day >= JOURNAL_START and value.get('date') == day and value.get('version') == 1 and value.get('payload', {}).get('date') == day:
                pages[day] = value
        except (ValueError, OSError, AttributeError):
            continue
    return pages, backfill()


def journal_day(day):
    day = journal_date(day)
    pages, notes = journal_records()
    dates = sorted(set(pages) | set(notes) | {today_value()})
    result = {'date': day, 'prev': max((d for d in dates if d < day), default=None),
              'next': min((d for d in dates if d > day), default=None)}
    if day in pages:
        return {**result, 'kind': 'page', **pages[day]}
    if day in notes:
        return {**result, 'kind': 'backfill', **notes[day]}
    return {**result, 'kind': 'empty'}


def journal_month(month):
    month = journal_date(month, month=True)
    pages, notes = journal_records()
    days = [{'date': day, 'kind': 'page' if day in pages else 'backfill',
             'count': len(notes.get(day, {}).get('sessions', []))}
            for day in sorted(set(pages) | set(notes)) if day.startswith(month)]
    return {'month': month, 'days': days, 'first': min(set(pages) | set(notes) | {today_value()})}
