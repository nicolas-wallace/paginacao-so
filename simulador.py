"""Motor de simulação dos algoritmos de substituição de páginas.

Usado tanto pela linha de comando (pager.py) quanto pelo servidor web (server.py).
Regras seguem o enunciado: menor frame livre primeiro, desempate pela carga mais
antiga, Clock com ponteiro que só anda em evicções, NRU zera o bit R a cada 4
referências, contadores LFU/MFU zerados quando a página é removida.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional

ALGOS = {
    "fifo": "FIFO",
    "lru": "LRU",
    "opt": "Ótimo",
    "clock": "Segunda Chance/Clock",
    "nru": "NRU",
    "lfu": "LFU",
    "mfu": "MFU",
}
INF = float("inf")
MAX_FRAMES = 100_000  # evita alocar memória absurda com --frames gigantesco


@dataclass
class Referencia:
    """Um acesso do traço: número da página e se foi escrita (W)."""
    pagina: int
    escrita: bool = False


@dataclass
class Frame:
    """Estado de controle de uma página residente em um frame."""
    pagina: int
    carga: int            # instante em que foi carregada (desempate / FIFO)
    ultimo: int           # instante do último acesso (LRU)
    contador: int = 1     # acessos desde a carga (LFU / MFU)
    r: int = 1            # bit de referência (Clock / NRU)
    m: int = 0            # bit de modificação (NRU / escritas em disco)
    proximo: float = INF  # próximo acesso futuro (Ótimo)


def formatar_passo(i: int, p: dict) -> str:
    """Linha do modo verbose: passo, página, frames e resultado."""
    estado = " ".join("." if v is None else str(v) for v in p["frames"])
    if p["hit"]:
        sufixo = "acerto"
    elif p["removed"] is None:
        sufixo = "falta"
    else:
        extra = ", escrita em disco" if p["wrote"] else ""
        sufixo = f"falta (remove {p['removed']}{extra})"
    return f"{i + 1:>2} ref={p['p']} [{estado}] {sufixo}"


@dataclass
class Resultado:
    algo: str
    frames: int
    total: int
    faltas: int = 0
    evicoes: int = 0
    escritas: int = 0
    final: List[Optional[int]] = field(default_factory=list)
    passos: List[dict] = field(default_factory=list)

    @property
    def taxa(self) -> float:
        return self.faltas * 100 / self.total if self.total else 0.0

    def resumo(self) -> str:
        col = lambda v: str("." if v is None else v).rjust(4)
        return "\n".join([
            f"Algoritmo: {ALGOS[self.algo]}",
            f"Frames: {self.frames}",
            f"Referências: {self.total}",
            f"Faltas de página: {self.faltas}",
            f"Taxa de faltas: {self.taxa:.2f}%",
            f"Evicções: {self.evicoes}",
            f"Escritas em disco: {self.escritas}",
            "Conjunto residente final:",
            "frame_ids:" + "".join(col(k) for k in range(self.frames)),
            "page_ids:".ljust(10) + "".join(col(v) for v in self.final),
        ])

    def linha_verbose(self, i: int) -> str:
        return formatar_passo(i, self.passos[i])

    def to_dict(self) -> dict:
        return {"algo": self.algo, "nome": ALGOS[self.algo], "frames": self.frames,
                "total": self.total, "faltas": self.faltas, "taxa": self.taxa,
                "evicoes": self.evicoes, "escritas": self.escritas,
                "final": self.final, "resumo": self.resumo(), "passos": self.passos}


def ler_traco(texto: str) -> List[Referencia]:
    """Lê um .trace: 'pagina' ou 'pagina R|W'; ignora vazias e comentários (#)."""
    refs: List[Referencia] = []
    for num, bruto in enumerate(re.split(r"\r\n|\r|\n", texto.lstrip("\ufeff")), 1):
        linha = bruto.split("#", 1)[0].strip()
        if not linha:
            continue
        p = linha.split()
        tipo = p[1].upper() if len(p) == 2 else "R"
        if len(p) > 2 or not re.fullmatch(r"[0-9]+", p[0]) or tipo not in ("R", "W"):
            raise ValueError(f"Linha {num}: referência inválida (“{linha}”).")
        refs.append(Referencia(int(p[0]), tipo == "W"))
    if not refs:
        raise ValueError("O traço não contém referências.")
    return refs


def simular(algo: str, n: int, refs: List[Referencia], guardar_passos: bool = True, ao_passo=None) -> Resultado:
    """Simula `algo` com `n` frames. `ao_passo(i, passo)` (opcional) recebe cada passo."""
    if algo not in ALGOS:
        raise ValueError(f"Algoritmo desconhecido: {algo}")
    if not isinstance(n, int) or isinstance(n, bool) or n < 1:
        raise ValueError("O número de frames deve ser um inteiro maior ou igual a 1.")
    if n > MAX_FRAMES:
        raise ValueError(f"O número de frames deve ser no máximo {MAX_FRAMES}.")

    # --- Estado da memória física -------------------------------------------------
    F: List[Optional[Frame]] = [None] * n  # F[k] = página no frame k (None = frame livre)
    onde: Dict[int, int] = {}  # página residente -> índice do frame (acerto em O(1))
    usados = 0                 # frames 0..usados-1 estão ocupados (nunca são liberados)
    ptr = 0                    # ponteiro do Clock (só anda em evicções)
    res = Resultado(algo, n, len(refs))

    # --- Ótimo: pré-cálculo do futuro ----------------------------------------------
    # prox[i] = índice da próxima referência à mesma página de refs[i] (INF se nunca mais).
    # Varre o traço de trás para frente guardando a última posição vista de cada página.
    # Assim o Ótimo não precisa olhar o futuro a cada falta: o Frame carrega `proximo`.
    prox = [INF] * len(refs)
    if algo == "opt":
        visto: Dict[int, int] = {}
        for i in range(len(refs) - 1, -1, -1):
            prox[i] = visto.get(refs[i].pagina, INF)
            visto[refs[i].pagina] = i

    # --- Critério de vítima: a página com MENOR chave é removida --------------------
    #  fifo: carga mais antiga            lru: último acesso mais antigo
    #  lfu : menor contador               mfu: maior contador (chave negada)
    #  nru : menor classe 2*R + M         opt: próximo acesso mais distante (chave negada;
    #        páginas sem acesso futuro têm proximo = INF, logo chave -INF e vão primeiro)
    #  clock não usa chave: tem laço próprio em vitima().
    chave = {"fifo": lambda f: f.carga, "lru": lambda f: f.ultimo, "lfu": lambda f: f.contador,
             "mfu": lambda f: -f.contador, "nru": lambda f: 2 * f.r + f.m,
             "opt": lambda f: -f.proximo, "clock": None}[algo]

    def vitima() -> int:
        """Devolve o índice do frame cuja página será removida (todos os frames ocupados)."""
        nonlocal ptr
        if algo == "clock":
            # Segunda chance: página com R=1 ganha nova chance (R vai a 0 e o ponteiro avança);
            # para na primeira com R=0. Termina sempre: após uma volta completa todos os R são 0.
            # O ponteiro fica nesse frame; quem chama o move uma posição após carregar a nova página.
            while F[ptr].r:
                F[ptr].r = 0
                ptr = (ptr + 1) % n
            return ptr
        # Menor chave; empate -> carga mais antiga (regra de desempate do enunciado).
        return min(range(n), key=lambda k: (chave(F[k]), F[k].carga))

    # --- Laço principal: uma iteração por referência -------------------------------
    for i, rf in enumerate(refs):
        idx = onde.get(rf.pagina, -1)  # frame onde a página está, ou -1 se ausente
        hit = idx >= 0
        removido, gravou = None, False
        if hit:
            # ACERTO: só atualiza os metadados usados pelos algoritmos.
            # Nota: `carga` NÃO muda no acerto (FIFO e desempate dependem do instante de carga).
            f = F[idx]
            f.ultimo, f.r, f.proximo = i, 1, prox[i]
            f.contador += 1
            if rf.escrita:
                f.m = 1  # página modificada (suja)
        else:
            # FALTA DE PÁGINA
            res.faltas += 1
            if usados < n:        # ainda há frame livre: usa o menor índice livre, sem evicção
                idx = usados
                usados += 1
            else:                 # memória cheia: evicção
                idx = vitima()
                v = F[idx]
                removido = v.pagina
                del onde[removido]
                res.evicoes += 1
                if v.m:           # página suja precisa ser gravada em disco antes de sair
                    res.escritas += 1
                    gravou = True
            # A nova página entra no frame escolhido: R=1, contador=1 (reinicia), M=1 se for escrita.
            F[idx] = Frame(rf.pagina, i, i, 1, 1, 1 if rf.escrita else 0, prox[i])
            onde[rf.pagina] = idx
            if algo == "clock" and removido is not None:
                # Após uma evicção o ponteiro avança para o frame seguinte ao da nova página.
                ptr = (idx + 1) % n
        # NRU: após a 4ª, 8ª, 12ª... referência zera o bit R de todas as páginas residentes.
        # (M não é zerado.) Roda depois de tratar a referência, como pede o enunciado.
        if algo == "nru" and (i + 1) % 4 == 0:
            for f in F[:usados]:
                f.r = 0
        # Registro do passo para o modo verbose / interface web.
        if guardar_passos or ao_passo:
            passo = {"p": rf.pagina, "w": rf.escrita, "hit": hit, "idx": idx,
                     "removed": removido, "wrote": gravou,
                     "frames": [f.pagina if f else None for f in F],
                     "cf": res.faltas, "ce": res.evicoes, "cw": res.escritas}
            if guardar_passos:
                res.passos.append(passo)
            if ao_passo:
                ao_passo(i, passo)
    res.final = [f.pagina if f else None for f in F]
    return res


def comparar(refs: List[Referencia], lista_frames: List[int]) -> Dict[str, list]:
    """Faltas, evicções e escritas de todos os algoritmos para cada tamanho de memória."""
    out = {}
    for algo in ALGOS:
        out[algo] = []
        for n in lista_frames:
            r = simular(algo, n, refs, guardar_passos=False)
            out[algo].append({"frames": n, "faltas": r.faltas, "evicoes": r.evicoes, "escritas": r.escritas})
    return out
