// Interface: toda a simulação é feita pelo servidor Python (server.py);
// aqui só desenhamos os passos recebidos.
const $ = id => document.getElementById(id);
const NOMES = {fifo:'FIFO', lru:'LRU', opt:'Ótimo', clock:'Segunda Chance/Clock', nru:'NRU', lfu:'LFU', mfu:'MFU'};
const MAXV = 300; // máximo de passos desenhados na linha do tempo e no verbose
let res = null, pos = 0, timer = null, seq = 0;

async function api(rota, corpo) {
  let r, d;
  try {
    r = await fetch(rota, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(corpo)});
    d = await r.json();
  } catch (e) {
    throw new Error('Não foi possível falar com o servidor Python. Ele está rodando (python3 server.py)?');
  }
  if (!r.ok) throw new Error(d.erro || 'Erro no servidor.');
  return d;
}
const showErr = m => { const e = $('err'); e.textContent = m; e.style.display = m ? 'block' : 'none'; };
function stop() { if (timer) { clearInterval(timer); timer = null; } $('bPlay').textContent = '▶ Reproduzir'; }
function invalidate() { stop(); seq++; res = null; pos = 0; showErr(''); render(); }
function lerFrames(v) {
  const n = Number(v);
  if (String(v).trim() === '' || !Number.isInteger(n) || n < 1 || n > 1000) throw new Error('Frames deve ser um inteiro entre 1 e 1000.');
  return n;
}
async function prepare() {
  if (res) return true;
  const id = ++seq;
  try {
    const d = await api('/api/simular', {algo:$('algo').value, frames:lerFrames($('frames').value), trace:$('trace').value});
    if (id !== seq) return false; // a configuração mudou durante a requisição
    res = d; pos = 0; showErr(''); return true;
  } catch (e) {
    if (id === seq) { res = null; pos = 0; showErr(e.message); render(); }
    return false;
  }
}
function verboseLine(s, i) {
  return String(i + 1).padStart(2) + ' ref=' + s.p + ' [' + s.frames.map(v => v === null ? '.' : v).join(' ') + '] ' +
    (s.hit ? 'acerto' : 'falta' + (s.removed !== null ? ' (remove ' + s.removed + (s.wrote ? ', escrita em disco' : '') + ')' : ''));
}
function render() {
  const last = res && pos ? res.passos[pos - 1] : null, from = Math.max(0, pos - MAXV);
  const s = res ? res.passos.slice(from, pos) : [];
  const f = last ? last.cf : 0;
  $('mRef').textContent = pos; $('mF').textContent = f;
  $('mT').textContent = pos ? (f / pos * 100).toFixed(2) + '%' : '—';
  $('mE').textContent = last ? last.ce : 0; $('mW').textContent = last ? last.cw : 0;
  $('mProg').textContent = res ? '· passo ' + pos + ' de ' + res.total + ' · ' + res.nome + ', ' + res.frames + ' frames' : '';
  $('bPrev').disabled = !res || pos === 0;
  $('bNext').disabled = res ? pos >= res.total : false;
  if (!res || !pos) {
    $('tl').innerHTML = '<p class="mut" style="margin:0">Use “Avançar” ou “Executar tudo” para começar.</p>';
  } else {
    let h = '<table class="tl"><tr><th>Passo</th>' + s.map((x, i) => '<th class="' + (x.hit ? 'h' : 'm') + (from + i === pos - 1 ? ' cur' : '') + '">' + (from + i + 1) + '</th>').join('') + '</tr>';
    h += '<tr><th>Ref</th>' + s.map(x => '<th>' + x.p + (x.w ? '<sup>W</sup>' : '') + '</th>').join('') + '</tr>';
    for (let k = 0; k < res.frames; k++) {
      h += '<tr><th>Frame ' + k + '</th>' + s.map(x => {
        const v = x.frames[k], c = x.idx === k ? (x.hit ? 'hc' : 'new') : (v === null ? 'empty' : '');
        return '<td class="' + c + '">' + (v === null ? '.' : v) + '</td>';
      }).join('') + '</tr>';
    }
    h += '<tr><th>Resultado</th>' + s.map(x => '<td class="' + (x.hit ? 'h' : 'm') + '">' + (x.hit ? 'acerto' : 'falta') + '</td>').join('') + '</tr>';
    h += '<tr><th>Saiu</th>' + s.map(x => '<td>' + (x.removed !== null ? x.removed + (x.wrote ? ' ●' : '') : '–') + '</td>').join('') + '</tr></table>';
    $('tl').innerHTML = (from ? '<p class="legend" style="margin:0 0 8px">Mostrando os últimos ' + MAXV + ' de ' + pos + ' passos.</p>' : '') + h;
    $('tl').scrollLeft = $('tl').scrollWidth;
  }
  $('verb').textContent = s.length ? (from ? '… ' + from + ' linhas anteriores omitidas …\n' : '') + s.map((x, i) => verboseLine(x, from + i)).join('\n') : 'Sem passos ainda.';
  $('sum').textContent = res && pos >= res.total ? res.resumo : 'O resumo aparece ao chegar ao último passo.';
}
async function comparar() {
  try {
    const fl = [...new Set($('cmpF').value.split(',').map(x => x.trim()).filter(Boolean).map(lerFrames))].sort((a, b) => a - b);
    if (!fl.length) throw new Error('Informe ao menos um número de frames.');
    const d = (await api('/api/comparar', {trace:$('trace').value, frames:fl})).resultados;
    showErr('');
    let h = '<table class="cmp"><tr><th>Algoritmo</th>' + fl.map(n => '<th>' + n + ' frames</th>').join('') + '<th>Belady</th></tr>';
    for (const a in NOMES) {
      const rs = d[a], bad = [];
      for (let i = 1; i < rs.length; i++) if (rs[i].faltas > rs[i - 1].faltas) bad.push(rs[i - 1].frames + '→' + rs[i].frames);
      h += '<tr><td>' + NOMES[a] + '</td>' + rs.map(r => '<td>' + r.faltas + ' (' + r.evicoes + ' / ' + r.escritas + ')</td>').join('') +
        '<td' + (bad.length ? ' class="bad"' : '') + '>' + (bad.length ? 'Sim: ' + bad.join(', ') : fl.length > 1 ? 'Não' : '—') + '</td></tr>';
    }
    $('cmp').innerHTML = h + '</table>';
  } catch (e) { showErr(e.message); }
}

$('algo').onchange = $('frames').oninput = $('trace').oninput = invalidate;
document.querySelectorAll('[data-p]').forEach(b => b.onclick = async () => {
  try { const r = await fetch('/traces/' + b.dataset.p); if (!r.ok) throw 0; $('trace').value = await r.text(); invalidate(); }
  catch (e) { showErr('Não foi possível carregar o exemplo.'); }
});
$('file').onchange = e => {
  const f = e.target.files[0]; if (!f) return;
  const r = new FileReader(); r.onload = () => { $('trace').value = r.result; invalidate(); };
  r.readAsText(f); e.target.value = '';
};
$('bRun').onclick = async () => { stop(); if (await prepare()) { pos = res.total; render(); } };
$('bNext').onclick = async () => { stop(); if (await prepare() && pos < res.total) { pos++; render(); } };
$('bPrev').onclick = () => { stop(); if (res && pos > 0) { pos--; render(); } };
$('bReset').onclick = () => { stop(); pos = 0; render(); };
$('bPlay').onclick = async () => {
  if (timer) { stop(); return; }
  if (!await prepare() || timer) return; // timer: segundo clique durante a requisição
  if (pos >= res.total) pos = 0;
  $('bPlay').textContent = '⏸ Pausar';
  timer = setInterval(() => { if (!res || pos >= res.total) { stop(); render(); return; } pos++; render(); }, 650);
  render();
};
$('bCmp').onclick = comparar;
fetch('/traces/silberschatz2001.trace').then(r => r.text()).then(t => { $('trace').value = t; }).catch(() => {});
render();
