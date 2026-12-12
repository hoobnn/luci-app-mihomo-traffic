"""在测试路由器上模拟 GET /connections，仅监听 127.0.0.1。"""

from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import math
import random
import sys
import time

# (来源 IP, 目标, 端口, 出口节点, 规则, 上传速率, 下载速率)，速率单位字节/秒
FLOWS = [
    ("192.168.1.20", "ipv4-c002-sin001-ix.1.oca.nflxvideo.net", 443, "🇸🇬 新加坡 01", "RuleSet(netflix)", 9e3, 2.4e6),
    ("192.168.1.10", "objects.githubusercontent.com", 443, "🇭🇰 香港 01", "RuleSet(github)", 2e4, 1.6e6),
    ("192.168.1.30", "cache1-hkg1.steamcontent.com", 443, "DIRECT", "RuleSet(steam)", 3e4, 3.1e6),
    ("192.168.1.40", "backup-bucket.s3.us-west-2.amazonaws.com", 443, "🇺🇸 美国 03", "Match", 1.2e6, 2e4),
    ("192.168.1.10", "chatgpt.com", 443, "🇺🇸 美国 03", "RuleSet(openai)", 6e4, 2.2e5),
    ("192.168.1.11", "rr3---sn-oguesn6r.googlevideo.com", 443, "🇯🇵 日本 02", "RuleSet(youtube)", 1e4, 8e5),
    ("192.168.1.12", "ipv4-c001-sin001-ix.1.oca.nflxvideo.net", 443, "🇸🇬 新加坡 01", "RuleSet(netflix)", 5e3, 6e5),
    ("192.168.1.50", "play.googleapis.com", 443, "🇭🇰 香港 01", "RuleSet(google)", 4e3, 9e4),
    ("192.168.1.60", "business.smartcamera.api.io.mi.com", 443, "DIRECT", "RuleSet(cn)", 1.1e5, 3e3),
    ("192.168.1.11", "weixin.qq.com", 443, "DIRECT", "RuleSet(cn)", 6e3, 3e4),
    ("192.168.1.10", "github.com", 443, "🇭🇰 香港 01", "RuleSet(github)", 8e3, 4e4),
    ("192.168.1.61", "api.io.mi.com", 443, "DIRECT", "RuleSet(cn)", 300, 500),
]

START = time.time()
totals = [[random.randint(1, 50) * 1_000_000, random.randint(1, 500) * 1_000_000] for _ in FLOWS]


def jitter(rate, t, i):
    # 带一点周期起伏的速率，曲线看起来像真实流量
    return max(0.0, rate * (0.75 + 0.35 * math.sin(t / 7 + i) + random.uniform(-0.15, 0.15)))


def tick(dt):
    t = time.time() - START
    for i, f in enumerate(FLOWS):
        u, d = jitter(f[5], t, i) * dt, jitter(f[6], t, i * 2) * dt
        totals[i][0] += int(u)
        totals[i][1] += int(d)


def connections():
    return {
        "downloadTotal": sum(x[1] for x in totals),
        "uploadTotal": sum(x[0] for x in totals),
        "memory": int(62e6 + random.uniform(-3e6, 3e6)),
        "connections": [
            {
                "id": f"demo-{i}",
                "metadata": {"type": "Tun", "sourceIP": f[0], "host": f[1], "destinationPort": str(f[2])},
                "upload": totals[i][0],
                "download": totals[i][1],
                "chains": [f[3]],
                "rule": f[4].split("(")[0],
                "rulePayload": f[4].split("(")[1].rstrip(")") if "(" in f[4] else "",
            }
            for i, f in enumerate(FLOWS)
        ],
    }


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/connections":
            self.send_error(404)
            return
        now = time.monotonic()
        tick(now - self.server.last)
        self.server.last = now
        body = json.dumps(connections()).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 19090
    with HTTPServer(("127.0.0.1", port), Handler) as server:
        server.last = time.monotonic()
        server.serve_forever()
