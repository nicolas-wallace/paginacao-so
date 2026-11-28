import subprocess
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
run = lambda *a: subprocess.run([sys.executable, str(RAIZ / "pager.py"), *a], capture_output=True, text=True, timeout=30)
SIL = str(RAIZ / "traces" / "silberschatz2001.trace")


class Cli(unittest.TestCase):
    def test_saida_do_enunciado(self):
        r = run("--algo", "lru", "--frames", "3", "--trace", SIL)
        esperado = ("Algoritmo: LRU\nFrames: 3\nReferências: 20\nFaltas de página: 12\nTaxa de faltas: 60.00%\n"
                    "Evicções: 9\nEscritas em disco: 0\nConjunto residente final:\n"
                    "frame_ids:   0   1   2\npage_ids:    1   0   7\n")
        self.assertEqual((r.returncode, r.stdout), (0, esperado))

    def test_verbose(self):
        r = run("--algo", "lru", "--frames", "3", "--trace", SIL, "--verbose")
        linhas = r.stdout.splitlines()
        self.assertEqual(linhas[3], " 4 ref=2 [2 0 1] falta (remove 7)")
        self.assertEqual(linhas[9], "10 ref=3 [4 3 2] falta (remove 0)")
        self.assertEqual(len(linhas), 20 + 10)

    def test_erros(self):
        self.assertEqual(run("--algo", "lru", "--frames", "0", "--trace", SIL).returncode, 2)
        self.assertEqual(run("--algo", "xyz", "--frames", "3", "--trace", SIL).returncode, 2)
        self.assertEqual(run("--algo", "lru", "--frames", "3", "--trace", "nao_existe").returncode, 1)
        r = run("--algo", "lru", "--frames", "1000000000", "--trace", SIL)
        self.assertEqual(r.returncode, 1)
        self.assertIn("Erro", r.stderr)


if __name__ == "__main__":
    unittest.main()
