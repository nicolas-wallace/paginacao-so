import http.client
import json
import socket
import sys
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import server  # noqa: E402

BELADY = "1\n2\n3\n4\n1\n2\n5\n1\n2\n3\n4\n5"


class Servidor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.porta = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def req(self, metodo, caminho, corpo=None):
        c = http.client.HTTPConnection("127.0.0.1", self.porta, timeout=3)
        c.request(metodo, caminho, body=corpo)
        r = c.getresponse()
        dado = r.read()
        c.close()
        return r.status, dado

    def post(self, rota, obj):
        corpo = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
        s, d = self.req("POST", rota, corpo)
        return s, json.loads(d)

    def test_estaticos(self):
        for c in ["/", "/app.js", "/style.css", "/traces/belady.trace"]:
            self.assertEqual(self.req("GET", c)[0], 200, c)

    def test_traversal_e_caminhos_invalidos(self):
        for c in ["/traces/../server.py", "/%2e%2e/server.py", "/..%2fserver.py", "/%00", "/traces/%00x", "/nada"]:
            self.assertEqual(self.req("GET", c)[0], 404, c)

    def test_simular(self):
        s, d = self.post("/api/simular", {"algo": "fifo", "frames": 3, "trace": BELADY})
        self.assertEqual((s, d["faltas"], len(d["passos"])), (200, 9, 12))

    def test_comparar(self):
        s, d = self.post("/api/comparar", {"frames": [4, 3], "trace": BELADY})
        self.assertEqual(s, 200)
        self.assertEqual([x["faltas"] for x in d["resultados"]["fifo"]], [9, 10])

    def test_requisicoes_invalidas_dao_400(self):
        ruins = [
            ("/api/simular", {"algo": [], "frames": 3, "trace": "1"}),
            ("/api/simular", {"algo": {}, "frames": 3, "trace": "1"}),
            ("/api/simular", {"algo": "fifo", "frames": True, "trace": "1"}),
            ("/api/simular", {"algo": "fifo", "frames": 3.0, "trace": "1"}),
            ("/api/simular", {"algo": "fifo", "frames": 0, "trace": "1"}),
            ("/api/simular", {"algo": "fifo", "frames": 1001, "trace": "1"}),
            ("/api/simular", {"algo": "fifo", "frames": 3, "trace": "1 X"}),
            ("/api/simular", {"algo": "fifo", "frames": 3}),
            ("/api/simular", {"algo": "fifo", "frames": 3, "trace": "99999999999999999999"}),
            ("/api/simular", b"lixo"),
            ("/api/simular", [1, 2]),
            ("/api/comparar", {"frames": [], "trace": "1"}),
            ("/api/comparar", {"frames": "3", "trace": "1"}),
            ("/api/comparar", {"frames": [[3]], "trace": "1"}),
            ("/api/comparar", {"frames": list(range(1, 40)), "trace": "1"}),
        ]
        for rota, corpo in ruins:
            s, d = self.post(rota, corpo)
            self.assertEqual(s, 400, (rota, corpo))
            self.assertIn("erro", d)

    def test_content_length_negativo(self):
        with socket.create_connection(("127.0.0.1", self.porta), timeout=3) as sk:
            sk.sendall(b"POST /api/simular HTTP/1.1\r\nHost: x\r\nContent-Length: -5\r\n\r\n")
            self.assertIn(b" 400 ", sk.recv(4096).split(b"\r\n")[0])

    def test_limite_passos(self):
        s, d = self.post("/api/simular", {"algo": "lru", "frames": 1000, "trace": "1\n" * 5000})
        self.assertEqual(s, 400)

    def test_rota_desconhecida(self):
        self.assertEqual(self.post("/api/xyz", {"trace": "1"})[0], 404)


if __name__ == "__main__":
    unittest.main()
