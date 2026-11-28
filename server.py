#!/usr/bin/env python3
"""Servidor web (só biblioteca padrão): serve a interface em web/ e expõe a API
   POST /api/simular  {algo, frames, trace}   -> resultado completo com passos
   POST /api/comparar {frames: [..], trace}   -> faltas/evicções/escritas de todos os algoritmos
Uso: python3 server.py [--porta 8000]"""
import argparse
import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from simulador import ALGOS, comparar, ler_traco, simular

RAIZ = Path(__file__).parent.resolve()
LIMITE_CORPO = 8 * 1024 * 1024
LIMITE_PASSOS = 4_000_000  # frames x referências na visualização passo a passo
MAX_FRAMES = 1000
MAX_TAMANHOS = 20          # tamanhos de memória por comparação
MAX_PAGINA = 2**53 - 1     # maior inteiro exato em JavaScript
TIPOS = {".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".trace": "text/plain"}


def inteiro(v, nome):
    if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= MAX_FRAMES:
        raise ValueError(f"{nome} deve ser um inteiro entre 1 e {MAX_FRAMES}.")
    return v


class Handler(BaseHTTPRequestHandler):
    def _enviar(self, codigo, corpo: bytes, tipo):
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(corpo)

    def _json(self, codigo, obj):
        self._enviar(codigo, json.dumps(obj).encode(), "application/json; charset=utf-8")

    def do_GET(self):
        try:
            caminho = unquote(urlparse(self.path).path)
            if caminho == "/":
                caminho = "/index.html"
            if caminho.startswith("/traces/"):
                base, rel = RAIZ / "traces", caminho[len("/traces/"):]
            else:
                base, rel = RAIZ / "web", caminho.lstrip("/")
            alvo = (base / rel).resolve()
            if base.resolve() not in alvo.parents or not alvo.is_file():
                raise FileNotFoundError
            corpo = alvo.read_bytes()
        except (ValueError, OSError):  # inclui bytes nulos e nomes inválidos
            return self._json(404, {"erro": "Não encontrado."})
        tipo = TIPOS.get(alvo.suffix) or mimetypes.guess_type(alvo.name)[0] or "text/plain"
        self._enviar(200, corpo, tipo + "; charset=utf-8")

    def do_POST(self):
        try:
            try:
                tam = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                raise ValueError("Content-Length inválido.")
            if tam < 0:
                raise ValueError("Content-Length inválido.")
            if tam > LIMITE_CORPO:
                return self._json(413, {"erro": "Traço grande demais."})
            try:
                dados = json.loads(self.rfile.read(tam) or b"{}")
                assert isinstance(dados, dict) and isinstance(dados.get("trace"), str)
            except (ValueError, AssertionError):
                raise ValueError("Requisição inválida.")
            refs = ler_traco(dados["trace"])
            if any(r.pagina > MAX_PAGINA for r in refs):
                raise ValueError(f"Número de página acima do máximo suportado ({MAX_PAGINA}).")
            rota = urlparse(self.path).path
            if rota == "/api/simular":
                algo = dados.get("algo")
                if not isinstance(algo, str) or algo not in ALGOS:
                    raise ValueError("Algoritmo desconhecido.")
                n = inteiro(dados.get("frames"), "Frames")
                if n * len(refs) > LIMITE_PASSOS:
                    raise ValueError("Traço grande demais para a visualização passo a passo "
                                     "(frames × referências acima de 4 milhões). A comparação não tem esse limite.")
                return self._json(200, simular(algo, n, refs).to_dict())
            if rota == "/api/comparar":
                fr = dados.get("frames")
                if not isinstance(fr, list) or not fr or len(fr) > MAX_TAMANHOS:
                    raise ValueError(f"Informe de 1 a {MAX_TAMANHOS} números de frames.")
                lista = sorted({inteiro(v, "Frames") for v in fr})
                return self._json(200, {"resultados": comparar(refs, lista)})
            return self._json(404, {"erro": "Rota desconhecida."})
        except ValueError as e:
            self._json(400, {"erro": str(e)})
        except Exception:  # qualquer falha inesperada vira resposta, não conexão derrubada
            self._json(500, {"erro": "Erro interno do servidor."})

    def log_message(self, fmt, *args):
        pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--porta", type=int, default=8000)
    ap.add_argument("--host", default="127.0.0.1")
    a = ap.parse_args()
    print(f"Interface em http://{a.host}:{a.porta}  (Ctrl+C para sair)")
    try:
        srv = ThreadingHTTPServer((a.host, a.porta), Handler)
    except OSError as e:
        raise SystemExit(f"Não foi possível abrir {a.host}:{a.porta} ({e}). Tente outra --porta.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
