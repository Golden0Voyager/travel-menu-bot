"""临时冒烟测试桩：为 web/index.html 提供假 API，验证 H5 渲染。用完即删。"""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web", "index.html")

PROFILE = {
    "id": 1, "target_language": "zh", "allergen_list": "Peanut, Shellfish", "ui_language": "zh",
    "home_currency": "CNY", "destination_country": "Indonesia", "daily_usage_count": 3,
    "last_reset_date": "2026-06-01",
}

REPORT = {
    "image_type": "menu",
    "menu_report": {
        "risk_summary": "3 道菜中 1 道含花生、1 道可能用虾酱，和你的过敏原冲突",
        "dishes": [
            {"seq": 1, "original_number": "5", "original_name": "Nasi Goreng Special",
             "translated_name": "印尼特色炒饭", "safety": "unsafe",
             "safety_reason": "常拌花生碎，且用虾酱（terasi）提味",
             "attributes": ["Halal"], "allergens": ["Peanut", "Shellfish"],
             "spice_level": 1, "price_original": "50K IDR", "price_converted": "约 22 元",
             "is_top_pick": False},
            {"seq": 2, "original_number": "8", "original_name": "Gado-Gado",
             "translated_name": "印尼蔬菜沙拉", "safety": "caution",
             "safety_reason": "沙爹酱里通常含花生",
             "attributes": ["Vegetarian"], "allergens": ["Peanut"],
             "spice_level": 0, "price_original": "35K IDR", "price_converted": "约 16 元",
             "is_top_pick": True},
            {"seq": 3, "original_number": "12", "original_name": "Soto Ayam",
             "translated_name": "印尼鸡汤", "safety": "safe", "safety_reason": None,
             "attributes": ["DF"], "allergens": [], "spice_level": 0,
             "price_original": "30K IDR", "price_converted": "约 13 元", "is_top_pick": True},
        ],
        "top3_reasons": [{"seq": 3, "reason": "招牌鸡汤，几乎不含常见过敏原"},
                         {"seq": 2, "reason": "蔬菜多，但要让店家把花生酱分开上"}],
        "cultural_note": "印尼菜常用花生酱和虾酱调味，点单可以直接说 tanpa kacang（不要花生）。",
    },
    "dish_report": None, "bill_report": None, "routing_note": None,
}


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *args):
        pass

    def _send(self, code, body, ctype):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False), "application/json; charset=utf-8")

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/app", "/app/", "/index.html"):
            with open(ROOT, "rb") as fh:
                self._send(200, fh.read(), "text/html; charset=utf-8")
        elif path == "/api/v1/user/profile":
            self._json(PROFILE)
        elif path == "/api/v1/menu/history":
            self._json({"sessions": [{"id": 1, "created_at": "2026-06-01 12:00:00",
                                       "image_type": "menu", "result_text": "巴厘岛小馆 · 3 道菜"}],
                         "total": 1})
        elif path.startswith("/api/v1/menu/analyze/"):
            self._json({"task_id": "t1", "status": "completed", "result": "", "session_id": 1,
                        "report": REPORT})
        elif path.startswith("/api/v1/menu/"):
            self._json({"id": 1, "created_at": "2026-06-01 12:00:00", "image_type": "menu",
                        "result_text": "", "dishes": [], "report": REPORT})
        else:
            self._json({"detail": "not found"}, 404)

    def do_POST(self):
        path = self.path.split("?")[0]
        length = int(self.headers.get("Content-Length") or 0)
        if length:
            self.rfile.read(length)
        if path == "/api/v1/auth/guest":
            self._json({"access_token": "a", "refresh_token": "r", "token_type": "bearer",
                        "expires_in": 604800})
        elif path == "/api/v1/menu/analyze":
            self._json({"task_id": "t1", "status": "queued"})
        elif path.endswith("/order"):
            self._json({"phrase_text": "Tolong tanpa kacang dan tanpa terasi, saya alergi. Terima kasih!"})
        else:
            self._json({"detail": "not found"}, 404)

    def do_PUT(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length:
            self.rfile.read(length)
        self._json(PROFILE)


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 8765), H).serve_forever()
