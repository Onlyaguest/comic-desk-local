"""融合入口：只绑定本机，复用离线优先的索引与账本。"""
import html, os, urllib.parse
from desk.paths import ROOT as HERE, APP
from desk.server import Handler as OriginalHandler, _json
from . import bridge, session_board, bounded_sync, image_catalog, governance, agent_status, morning, portable
from desk import publish


class Handler(OriginalHandler):
    def allowed(self):
        return self.headers.get('Host', '').split(':')[0] in ('127.0.0.1', 'localhost')

    def do_GET(self):
        if not self.allowed():
            return _json(self, 403, {'error': '仅本机访问'})
        path = urllib.parse.urlparse(self.path).path
        if path in ('/api/desk/morning', '/api/desk/morning/refresh', '/api/desk/inbox',
                    '/api/desk/journal/day', '/api/desk/journal/month') or path.startswith('/api/desk/skills/'):
            return self.preview_get(path)
        if path == '/api/health':
            return _json(self, 200, {'ok': True, 'root': str(HERE), 'version': 'desk-fusion-release', 'revision':'2.2', 'pid': os.getpid()})
        if path == '/api/desk/images':
            q=urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            one=lambda k,d='':q.get(k,[d])[0]
            try:return _json(self,200,image_catalog.catalog(one('q'),one('source'),one('status'),one('offset',0),one('limit',24)))
            except (ValueError,OSError):return _json(self,400,{'error':'图片查询参数无效'})
        if path in ('/api/desk/image','/api/index/image'):
            q=urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query);key=q.get('id',[''])[0]
            try:return image_catalog.serve(self,key,q.get('mode',['thumb'])[0])
            except (ValueError,RuntimeError,OSError) as e:
                try:image_catalog.FAILURES[key]={'reason':str(e)[:150],'at':__import__('time').time(),'revision':image_catalog.revision(image_catalog.row_for(key))}
                except ValueError:pass
                return _json(self,422,{'error':str(e)[:150]})
        if path == '/api/index/cover':return _json(self,200,image_catalog.cover())
        if path == '/api/desk/evidence':
            q=urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            try:
                p=governance.registered_evidence(q.get('receipt',[''])[0],int(q.get('index',['0'])[0]));data=p.read_bytes()
                if p.suffix!='.html':data=('<!doctype html><html lang=zh-CN><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>回写核对依据</title><body style="max-width:900px;margin:30px auto;padding:20px;color:#302519;background:#fff6df;font:15px/1.8 -apple-system,PingFang SC,sans-serif"><h1>'+html.escape(p.name)+'</h1><pre style="white-space:pre-wrap;overflow-wrap:anywhere">'+html.escape(data.decode('utf-8',errors='replace'))+'</pre></body></html>').encode()
                self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.send_header('Content-Security-Policy',"default-src 'none'; img-src data: 'self'; style-src 'unsafe-inline'; sandbox");self.end_headers();self.wfile.write(data);return
            except ValueError as e:return _json(self,404,{'error':str(e)})
        if path == '/api/desk/card':
            q=urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            try:return _json(self,200,session_board.card_detail(q.get('id',[''])[0]))
            except ValueError as e:return _json(self,404,{'error':str(e)})
        if path == '/api/desk/board':
            q=urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            raw=q.get('days',['7'])[0]
            days={'7':7,'30':30,'all':0}.get(raw,7)
            pins=q.get('pin',[])[:12]
            return _json(self,200,session_board.snapshot(days=days,pins=pins))
        if path == '/api/desk/agent-status':
            return _json(self, 200, agent_status.summary())
        if path == '/api/desk/space':
            return _json(self, 200, bridge.state())
        if path in ('/publish', '/publish/'):
            return self._static('publish/index.html')
        if path.startswith('/api/publish/'):
            return self.publish_get(path)
        if path in ('/', '/index.html'):
            return self._static('index.html')
        if path.startswith('/desk-v2/'):
            return self.version_file(path[len('/desk-v2/'):])
        if path == '/js/index-refresh.js':return self.version_file('index-refresh.js')
        if path == '/original.html':
            return self._static('original.html')
        # v2/data、源码和凭据均不作为静态资源暴露。
        return super().do_GET()

    def preview_get(self, path):
        origin = self.headers.get('Origin')
        if self.headers.get('Sec-Fetch-Site') == 'cross-site' or (origin and origin != 'http://' + self.headers.get('Host', '')):
            return _json(self, 403, {'error': '仅接受同源读取'})
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query, keep_blank_values=True)
        try:
            if path in ('/api/desk/journal/day', '/api/desk/journal/month'):
                key = 'date' if path.endswith('/day') else 'month'
                if set(q) != {key} or len(q[key]) != 1:
                    raise ValueError('日期参数无效')
                value = morning.journal_day(q[key][0]) if key == 'date' else morning.journal_month(q[key][0])
            elif path == '/api/desk/skills/summary/file':
                if set(q) - {'id', 'download'} or len(q.get('id', [])) != 1 or len(q.get('download', ['0'])) != 1:
                    raise ValueError('文件编号无效')
                data = portable.artifact(q['id'][0]).read_bytes()
                download = q.get('download', ['0'])[0] == '1'
                if not download:
                    data = ('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>已登记会话总结</title><pre style="white-space:pre-wrap;max-width:900px;margin:24px auto;padding:20px">' + html.escape(data.decode('utf-8')) + '</pre></html>').encode()
                self.send_response(200)
                self.send_header('Content-Type', 'text/markdown; charset=utf-8' if download else 'text/html; charset=utf-8')
                if download:
                    self.send_header('Content-Disposition', 'attachment; filename="session-summary.md"')
                self.send_header('Content-Security-Policy', "default-src 'none'; style-src 'unsafe-inline'; sandbox allow-downloads")
                self.send_header('Content-Length', str(len(data)))
                self.send_header('Cache-Control', 'no-store'); self.end_headers(); self.wfile.write(data)
                return
            else:
                if q:
                    raise ValueError('此入口不接受参数')
                readers = {'/api/desk/morning': morning.today_snapshot,
                           '/api/desk/morning/refresh': morning.refresh_status,
                           '/api/desk/inbox': portable.snapshot,
                           '/api/desk/skills/summary/status': portable.status,
                           '/api/desk/skills/github/status': lambda: portable.status('github')}
                if path not in readers:
                    return _json(self, 404, {'error': '没有此入口'})
                value = readers[path]()
            return _json(self, 200, value)
        except (ValueError, OSError, TypeError):
            return _json(self, 400, {'error': '登记数据或参数无效，请核对本机配置'})

    def publish_get(self, path):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        one = lambda k: q.get(k, [''])[0]
        try:
            if path == '/api/publish/state':
                return _json(self, 200, publish.state())
            if path == '/api/publish/gallery':
                return _json(self, 200, publish.gallery())
            if path == '/api/publish/post':
                return _json(self, 200, publish.post(one('id')))
            if path == '/api/publish/diff':
                c = publish.compare(publish.find(one('id')))
                return _json(self, 200, {'ok': bool(c), 'diff': c})
            if path == '/api/publish/file':
                p = publish.file_bytes(one('id'), one('p'))
                data = p.read_bytes()
                mime = 'image/svg+xml' if p.suffix.lower() == '.svg' else (__import__('mimetypes').guess_type(str(p))[0] or 'application/octet-stream')
                self.send_response(200); self.send_header('Content-Type', mime); self.send_header('Content-Length', str(len(data)))
                self.send_header('Cache-Control', 'no-store'); self.send_header('Content-Security-Policy', "default-src 'none'; style-src 'unsafe-inline'; sandbox")
                self.end_headers(); self.wfile.write(data); return
        except ValueError as e:
            return _json(self, 404, {'ok': False, 'error': str(e)})
        return _json(self, 404, {'ok': False, 'error': '没有这个接口'})

    def publish_post(self):
        if not self.allowed():
            return _json(self, 403, {'error': '仅本机访问'})
        origin = self.headers.get('Origin')
        if (origin and origin != 'http://' + self.headers.get('Host', '')) or self.headers.get('Sec-Fetch-Site') == 'cross-site':
            return _json(self, 403, {'error': '仅接受同源操作'})
        n = int(self.headers.get('Content-Length', '0') or 0)
        if n > 65536:
            return _json(self, 400, {'error': '内容太长'})
        try:
            body = __import__('json').loads(self.rfile.read(n) or b'{}')
            if not isinstance(body, dict):
                raise ValueError('格式不对')
            return _json(self, 200, publish.action(body))
        except ValueError as e:
            return _json(self, 400, {'ok': False, 'error': str(e)})

    def version_file(self, rel):
        p = (APP / 'fusion' / rel).resolve()
        if not p.is_relative_to((APP / 'fusion').resolve()) or not p.is_file():
            return _json(self, 404, {'error': '没有这个文件'})
        body = p.read_bytes()
        mime = {'.html': 'text/html', '.css': 'text/css', '.js': 'application/javascript'}.get(p.suffix, 'application/octet-stream')
        self.send_response(200)
        self.send_header('Content-Type', mime + '; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        route=urllib.parse.urlparse(self.path).path
        if route == '/api/desk/morning/refresh' or route.startswith('/api/desk/skills/') or route == '/api/desk/morning/schedule':
            if not self.allowed():
                return _json(self, 403, {'error': '仅本机访问'})
            origin = self.headers.get('Origin')
            if self.headers.get('Sec-Fetch-Site') == 'cross-site' or (origin and origin != 'http://' + self.headers.get('Host', '')):
                return _json(self, 403, {'error': '仅接受同源操作'})
            try:
                n = int(self.headers.get('Content-Length', '0'))
                if n < 0 or n > 512:
                    raise ValueError()
                body = __import__('json').loads(self.rfile.read(n) or b'{}')
                if route != '/api/desk/morning/refresh':
                    return _json(self, 409, {'error': '本预览未接入执行工具，不运行模型、脚本或外部写入'})
                if body != {}:
                    raise ValueError()
                return _json(self, 200, morning.start_refresh())
            except (ValueError, TypeError):
                return _json(self, 400, {'error': '刷新不接受命令、路径或其他参数'})
        if route == '/api/publish/action':
            return self.publish_post()
        if route not in ('/api/desk/space/refresh','/api/desk/sync-index','/api/desk/image-fetch','/api/desk/image-cover'):
            return super().do_POST()
        if not self.allowed():
            return _json(self, 403, {'error': '仅本机访问'})
        origin = self.headers.get('Origin')
        if (origin and origin != 'http://' + self.headers.get('Host', '')) or self.headers.get('Sec-Fetch-Site') == 'cross-site':
            return _json(self, 403, {'error': '仅接受同源操作'})
        if int(self.headers.get('Content-Length', '0')) > 512:
            return _json(self, 400, {'error': '刷新不接受远端地址或命令参数'})
        raw=self.rfile.read(int(self.headers.get('Content-Length','0')))
        if route in ('/api/desk/image-fetch','/api/desk/image-cover'):
            try:
                body=__import__('json').loads(raw or '{}')
                result=image_catalog.fetch(str(body.get('id','')),bool(body.get('retry'))) if route.endswith('fetch') else image_catalog.set_cover(str(body.get('id','')))
                return _json(self,200 if result.get('ok') else 422,result)
            except (ValueError,RuntimeError):return _json(self,400,{'error':'图片未登记或当前不可读取'})
        if route == '/api/desk/sync-index':
            result=bounded_sync.run()
            return _json(self,200 if result.get('ok') else 502,result)
        result = bridge.refresh()
        return _json(self, 200 if result['ok'] and not result['error'] else 502, result)
