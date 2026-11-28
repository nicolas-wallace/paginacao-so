# Simulador de Substituição de Páginas

Atividade prática de Sistemas Operacionais (UFC): simulador dos algoritmos **FIFO, LRU, Ótimo, Segunda Chance/Clock, NRU, LFU e MFU**.

- **Python** (somente biblioteca padrão): motor de simulação, linha de comando e servidor.
- **JavaScript**: interface web que consome a API do servidor, com execução passo a passo, métricas, modo verbose e comparação entre algoritmos (com detecção da anomalia de Belady).

## Requisitos
Python 3.8 ou superior. Não há dependências para instalar.

## Linha de comando
```bash
python3 pager.py --algo <ALGO> --frames <N> --trace <arquivo> [--verbose]
python3 pager.py --algo lru --frames 3 --trace traces/silberschatz2001.trace --verbose
```
`--algo`: `fifo`, `lru`, `opt`, `clock`, `nru`, `lfu` ou `mfu`.

## Interface web
```bash
python3 server.py            # abre em http://127.0.0.1:8000
python3 server.py --porta 9000
```
Abra o endereço no navegador. Dá para colar uma cadeia de referências, enviar um `.trace` ou usar os exemplos.

## Testes
```bash
python3 -m unittest discover -s tests
```
Os testes conferem as tabelas de resultados do enunciado, o formato de saída e invariantes (por exemplo, o Ótimo nunca perde para os outros).

## Estrutura
```
simulador.py   motor: leitura do traço, algoritmos, métricas, comparação
pager.py       CLI exigida pelo enunciado
server.py      servidor HTTP (arquivos estáticos + API JSON)
web/           interface (index.html, style.css, app.js)
traces/        silberschatz2001.trace, belady.trace, escritas.trace
tests/         testes automatizados
```

## API
- `POST /api/simular` com `{"algo": "lru", "frames": 3, "trace": "7\n0\n..."}` devolve métricas, resumo e os passos.
- `POST /api/comparar` com `{"frames": [3, 4], "trace": "..."}` devolve faltas, evicções e escritas de todos os algoritmos.

## Formato do .trace
Uma referência por linha: `pagina` ou `pagina R|W`. Linhas em branco e comentários (`#`) são ignorados.
