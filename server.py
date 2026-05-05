import json
import os
from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib.request import Request, urlopen
from urllib.error import URLError
from datetime import datetime

# 读取 .env 文件
def load_env():
    env_path = os.path.join(os.path.dirname(__file__), '.env')
    if os.path.exists(env_path):
        with open(env_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, _, val = line.partition('=')
                    key = key.strip()
                    val = val.strip().strip('"\'')
                    os.environ.setdefault(key, val)

load_env()

WEBHOOK_URL = os.environ.get('FEISHU_WEBHOOK_URL', '')
PORT = int(os.environ.get('PORT', 3000))


def send_to_feishu(order_data):
    """发送订单到飞书机器人"""
    if not WEBHOOK_URL or 'your_webhook_id_here' in WEBHOOK_URL:
        return {'code': -1, 'msg': '请在 .env 文件中配置 FEISHU_WEBHOOK_URL'}

    items = order_data['items']
    total = order_data['total']
    time_str = order_data['time']
    note = order_data.get('note', '')

    item_lines = '\n'.join(
        f"{i + 1}. **{item['name']}** ×{item['qty']}"
        for i, item in enumerate(items)
    )

    elements = [
        {
            'tag': 'div',
            'text': {
                'tag': 'lark_md',
                'content': f"**⏱ 下单时间**：{time_str}"
            }
        },
        {'tag': 'hr'},
        {
            'tag': 'div',
            'text': {
                'tag': 'lark_md',
                'content': f"**📋 菜品清单**（共 {total} 道）\n\n{item_lines}"
            }
        }
    ]

    if note:
        elements.append({'tag': 'hr'})
        elements.append({
            'tag': 'div',
            'text': {
                'tag': 'lark_md',
                'content': f"**📝 备注**：{note}"
            }
        })

    payload = json.dumps({
        'msg_type': 'interactive',
        'card': {
            'header': {
                'title': {'tag': 'plain_text', 'content': '🍽️ 新订单'},
                'template': 'orange'
            },
            'elements': elements
        }
    }).encode('utf-8')

    try:
        req = Request(WEBHOOK_URL, data=payload, headers={'Content-Type': 'application/json'})
        resp = urlopen(req)
        result = json.loads(resp.read())
        return result
    except URLError as e:
        return {'code': -1, 'msg': str(e)}


class OrderHandler(SimpleHTTPRequestHandler):
    """HTTP 请求处理"""

    def do_POST(self):
        if self.path == '/api/order':
            content_len = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(content_len)
            order_data = json.loads(body)

            print(f'[收到订单] {json.dumps(order_data, ensure_ascii=False)}')
            print(f'[Webhook URL] {WEBHOOK_URL[:60]}...')

            result = send_to_feishu(order_data)

            print(f'[飞书响应] {json.dumps(result, ensure_ascii=False)}')

            if result.get('code') == 0:
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({'success': True}).encode('utf-8'))
            else:
                self.send_response(500)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({
                    'success': False,
                    'error': result.get('msg', '发送失败')
                }).encode('utf-8'))
        else:
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b'Not Found')

    def do_GET(self):
        # 健康检查
        if self.path == '/api/health':
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            configured = bool(WEBHOOK_URL) and 'your_webhook_id_here' not in WEBHOOK_URL
            self.wfile.write(json.dumps({
                'ok': True,
                'webhook_configured': configured
            }).encode('utf-8'))
        else:
            super().do_GET()


def main():
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    server = HTTPServer(('0.0.0.0', PORT), OrderHandler)
    print(f'[OK] 菜单服务已启动: http://localhost:{PORT}')
    if not WEBHOOK_URL or 'your_webhook_id_here' in WEBHOOK_URL:
        print('[!] 请先配置 .env 文件中的 FEISHU_WEBHOOK_URL')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\n服务已停止')
        server.server_close()


if __name__ == '__main__':
    main()
