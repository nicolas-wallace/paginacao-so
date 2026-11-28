#!/usr/bin/env python3
"""Interface de linha de comando:
   python3 pager.py --algo <ALGO> --frames <N> --trace <arquivo> [--verbose]"""
import argparse
import os
import sys

from simulador import ALGOS, formatar_passo, ler_traco, simular


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="pager", description="Simulador de substituição de páginas")
    ap.add_argument("--algo", required=True, type=str.lower, choices=list(ALGOS),
                    help="fifo, lru, opt, clock, nru, lfu ou mfu")
    ap.add_argument("--frames", required=True, type=int, help="número de frames (>= 1)")
    ap.add_argument("--trace", required=True, help="arquivo .trace de referências")
    ap.add_argument("--verbose", action="store_true", help="mostra o estado dos frames a cada referência")
    a = ap.parse_args(argv)
    if a.frames < 1:
        ap.error("--frames deve ser um inteiro maior ou igual a 1")
    try:
        with open(a.trace, encoding="utf-8-sig") as f:
            refs = ler_traco(f.read())
    except (OSError, UnicodeDecodeError, ValueError) as e:
        print(f"Erro: {e}", file=sys.stderr)
        return 1
    try:
        ao_passo = (lambda i, passo: print(formatar_passo(i, passo))) if a.verbose else None
        res = simular(a.algo, a.frames, refs, guardar_passos=False, ao_passo=ao_passo)
        print(res.resumo())
        sys.stdout.flush()
    except ValueError as e:
        print(f"Erro: {e}", file=sys.stderr)
        return 1
    except BrokenPipeError:  # ex.: pager ... | head
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
    return 0


if __name__ == "__main__":
    sys.exit(main())
