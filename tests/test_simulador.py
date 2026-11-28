import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from simulador import ALGOS, ler_traco, simular  # noqa: E402

T = Path(__file__).resolve().parent.parent / "traces"
ler = lambda nome: ler_traco((T / nome).read_text())
ORDEM = ["fifo", "lru", "opt", "clock", "nru", "lfu", "mfu"]


class Tabelas(unittest.TestCase):
    def faltas(self, nome, n):
        refs = ler(nome)
        return [simular(a, n, refs).faltas for a in ORDEM]

    def test_silberschatz(self):
        self.assertEqual(self.faltas("silberschatz2001.trace", 3), [15, 12, 9, 14, 10, 13, 15])
        self.assertEqual(self.faltas("silberschatz2001.trace", 4), [10, 8, 8, 9, 9, 9, 12])

    def test_belady(self):
        self.assertEqual(self.faltas("belady.trace", 3)[:3], [9, 10, 7])
        self.assertEqual(self.faltas("belady.trace", 4)[:3], [10, 8, 6])

    def test_escritas(self):
        refs = ler("escritas.trace")
        esperado = {"fifo": (6, 3, 3), "lru": (9, 6, 3), "clock": (8, 5, 3), "nru": (9, 6, 2)}
        for a, v in esperado.items():
            r = simular(a, 3, refs)
            self.assertEqual((r.faltas, r.evicoes, r.escritas), v, a)

    def test_resumo_lru(self):
        r = simular("lru", 3, ler("silberschatz2001.trace"))
        self.assertIn("Taxa de faltas: 60.00%", r.resumo())
        self.assertIn("frame_ids:   0   1   2\npage_ids:    1   0   7", r.resumo())
        self.assertEqual(r.linha_verbose(3), " 4 ref=2 [2 0 1] falta (remove 7)")
        self.assertEqual(r.linha_verbose(4), " 5 ref=0 [2 0 1] acerto")


class Traco(unittest.TestCase):
    def test_formato(self):
        refs = ler_traco("\ufeff# c\n\n1 w\r\n2\n3 R # fim\n")
        self.assertEqual([(r.pagina, r.escrita) for r in refs], [(1, True), (2, False), (3, False)])

    def test_invalidos(self):
        for ruim in ["1 X", "a", "-3", "1 R W", "", "# so\n"]:
            with self.assertRaises(ValueError):
                ler_traco(ruim)

    def test_invariantes(self):
        random.seed(1)
        for k in range(100):
            refs = ler_traco("\n".join(f"{random.randrange(8)} {random.choice('RW')}" for _ in range(60)))
            n = 1 + k % 5
            rs = {a: simular(a, n, refs) for a in ALGOS}
            for r in rs.values():
                self.assertEqual(r.evicoes, max(0, r.faltas - n))
                self.assertLessEqual(r.escritas, r.evicoes)
                self.assertLessEqual(rs["opt"].faltas, r.faltas)


if __name__ == "__main__":
    unittest.main()
