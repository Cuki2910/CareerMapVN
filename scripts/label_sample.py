"""Local labelling page for crawl_label_sample.csv.

Run from the scripts folder:
    python label_sample.py
then label in the browser tab it opens. Every answer is written to the CSV straight away
(UTF-8, same columns), so you can stop at any time and carry on later. Ctrl+C stops the server.

Keys: 1 / 2 = industry right / wrong, 3 / 4 = job category right / wrong,
      ← / → = previous / next posting, 0 = clear both answers.
"""
import argparse
import csv
import json
import os
import tempfile
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ANSWER_COLUMNS = ('industry_ok', 'job_category_ok')
LOCK = threading.Lock()


def read_rows(path):
    with open(path, encoding='utf-8', newline='') as f:
        reader = csv.DictReader(f)
        return reader.fieldnames, list(reader)


def write_rows(path, fieldnames, rows):
    # Write to a temp file, then swap it in, so a crash never leaves a half-written CSV
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix='.tmp')
    with os.fdopen(fd, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    os.replace(tmp, path)


PAGE = r'''<!DOCTYPE html>
<html lang="vi"><head><meta charset="utf-8"><title>Label crawl sample</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  :root { --bg:#f6f7f9; --card:#fff; --ink:#191919; --muted:#666; --line:#e3e5e8;
          --good:#1a7f45; --good-bg:#e6f4ec; --bad:#b3261e; --bad-bg:#fbe9e7; --accent:#257de0; }
  * { box-sizing:border-box; }
  body { margin:0; font:15px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
         background:var(--bg); color:var(--ink); display:grid; grid-template-columns:230px 1fr; height:100vh; }
  aside { border-right:1px solid var(--line); background:var(--card); overflow-y:auto; padding:16px 10px; }
  aside h2 { font-size:13px; text-transform:uppercase; letter-spacing:.04em; color:var(--muted); margin:0 6px 8px; }
  .bar { height:6px; background:var(--line); border-radius:3px; margin:0 6px 6px; overflow:hidden; }
  .bar > div { height:100%; background:var(--accent); transition:width .2s; }
  .count { font-size:13px; color:var(--muted); margin:0 6px 14px; }
  .grid { display:grid; grid-template-columns:repeat(5, 1fr); gap:4px; }
  .grid button { border:1px solid var(--line); background:#fff; border-radius:6px; padding:5px 0; font-size:12px;
                 cursor:pointer; color:var(--muted); position:relative; }
  .grid button.half { background:#eef4fc; }
  .grid button.done { background:var(--accent); color:#fff; border-color:var(--accent); }
  .grid button.cur { outline:2px solid var(--ink); outline-offset:1px; }
  .grid button.flag::after { content:""; position:absolute; top:2px; right:2px; width:6px; height:6px;
                             border-radius:50%; background:var(--bad); }
  main { overflow-y:auto; padding:28px 36px 40px; }
  .wrap { max-width:860px; margin:0 auto; }
  .top { display:flex; justify-content:space-between; align-items:center; color:var(--muted); font-size:13px; margin-bottom:10px; }
  h1 { font-size:22px; line-height:1.3; margin:0 0 4px; }
  .company { color:var(--muted); margin-bottom:6px; }
  a.open { color:var(--accent); text-decoration:none; font-size:14px; }
  a.open:hover { text-decoration:underline; }
  .card { background:var(--card); border:1px solid var(--line); border-radius:10px; padding:18px 20px; margin-top:18px; }
  .card h3 { margin:0 0 2px; font-size:13px; text-transform:uppercase; letter-spacing:.04em; color:var(--muted); }
  .hint { font-size:13px; color:var(--muted); margin:0 0 12px; }
  .pred { font-size:19px; font-weight:600; margin:2px 0 10px; }
  dl { display:grid; grid-template-columns:150px 1fr; gap:4px 12px; margin:0 0 14px; font-size:14px; }
  dt { color:var(--muted); } dd { margin:0; }
  .src { display:inline-block; font-size:12px; padding:1px 7px; border-radius:10px; background:#eef0f3; color:var(--muted); }
  .btns { display:flex; gap:10px; }
  .btns button { flex:1; padding:10px; font-size:15px; border-radius:8px; border:1px solid var(--line);
                 background:#fff; cursor:pointer; color:var(--ink); }
  .btns button kbd { font:12px ui-monospace, Menlo, monospace; color:var(--muted); margin-left:6px; }
  .btns button.y.on { background:var(--good-bg); border-color:var(--good); color:var(--good); font-weight:600; }
  .btns button.n.on { background:var(--bad-bg); border-color:var(--bad); color:var(--bad); font-weight:600; }
  .nav { display:flex; justify-content:space-between; margin-top:20px; }
  .nav button { padding:8px 16px; border-radius:8px; border:1px solid var(--line); background:#fff; cursor:pointer; font-size:14px; }
  .keys { font-size:12px; color:var(--muted); text-align:center; margin-top:16px; }
  .saved { transition:opacity .4s; }
  .err { color:var(--bad); }
</style></head><body>
<aside>
  <h2>Progress</h2>
  <div class="bar"><div id="bar"></div></div>
  <div class="count" id="count"></div>
  <div class="grid" id="grid"></div>
  <p class="count" style="margin-top:14px">Blue = both answered, light = one answered, red dot = an answer is ✗.</p>
</aside>
<main><div class="wrap">
  <div class="top"><span id="pos"></span><span class="saved" id="saved"></span></div>
  <h1 id="title"></h1>
  <div class="company" id="company"></div>
  <a class="open" id="url" target="_blank" rel="noopener noreferrer">Open the posting on TopCV ↗</a>

  <div class="card">
    <h3>Industry</h3>
    <p class="hint">Right if the group fits what the <b>company</b> does, not what the job is (a data analyst at a school is Education).</p>
    <div class="pred" id="industry"></div>
    <dl>
      <dt>Company's "Ngành nghề"</dt><dd id="nganh"></dd>
      <dt>Taken from</dt><dd id="isrc"></dd>
    </dl>
    <div class="btns">
      <button class="y" data-col="industry_ok" data-v="y">✓ Right<kbd>1</kbd></button>
      <button class="n" data-col="industry_ok" data-v="n">✗ Wrong<kbd>2</kbd></button>
    </div>
  </div>

  <div class="card">
    <h3>Job category</h3>
    <p class="hint">Right if the category fits what the <b>job</b> is, among VietJobs' 16 categories.</p>
    <div class="pred" id="category"></div>
    <dl>
      <dt>Crawler's job category</dt><dd id="cattext"></dd>
      <dt>Taken from</dt><dd id="csrc"></dd>
    </dl>
    <div class="btns">
      <button class="y" data-col="job_category_ok" data-v="y">✓ Right<kbd>3</kbd></button>
      <button class="n" data-col="job_category_ok" data-v="n">✗ Wrong<kbd>4</kbd></button>
    </div>
  </div>

  <div class="nav">
    <button id="prev">← Previous</button>
    <button id="nextOpen">Next unanswered</button>
    <button id="next">Next →</button>
  </div>
  <p class="keys">1/2 industry ✓/✗ · 3/4 category ✓/✗ · ←/→ move · 0 clear · moves on by itself once both are answered</p>
</div></main>
<script>
const SOURCES = {
  page: 'the company box on the TopCV page', llm: "the crawler's industry text (no company box)",
  unmapped: 'company box, but no code in industry_map.csv', none: 'nothing: no industry found',
  topcv: 'the TopCV category pages it was listed on', 'topcv+text': 'TopCV pages disagreed; the job text broke the tie',
  text: 'the job text only', unresolved: 'TopCV pages disagreed and the text could not decide',
};
const CATEGORIES_EN = {
  'kinh_doanh_bán_hàng_chăm_sóc_khách_hàng': 'Sales and customer service',
  'sản_xuất_lao_động_phổ_thông_cơ_khí': 'Manufacturing, manual labour and mechanics',
  'marketing_truyền_thông_quảng_cáo_nội_dung': 'Marketing, media and content',
  'tài_chính_kế_toán_ngân_hàng_bảo_hiểm': 'Finance, accounting, banking and insurance',
  'du_lịch_nhà_hàng_khách_sạn_dịch_vụ': 'Tourism, restaurants, hotels and services',
  'thiết_kế_nghệ_thuật_giải_trí_truyền_hình_báo_chí': 'Design, arts, entertainment and press',
  'nhân_sự_hành_chính_pháp_chế_tư_vấn': 'HR, admin, legal and consulting',
  'xây_dựng_kiến_trúc_bất_động_sản': 'Construction, architecture and real estate',
  'công_nghệ_thông_tin_kỹ_thuật_số': 'IT and digital technology',
  'logistics_vận_tải_chuỗi_cung_ứng': 'Logistics, transport and supply chain',
  'kỹ_thuật_điện_điện_tử_viễn_thông': 'Electrical, electronics and telecom engineering',
  'giáo_dục_đào_tạo_nghiên_cứu': 'Education, training and research',
  'y_tế_dược_chăm_sóc_sức_khỏe_công_nghệ_sinh_học': 'Health, pharmacy and biotech',
  'ngôn_ngữ_dịch_thuật': 'Languages and translation',
  'nhóm_nghề_khác': 'Other occupations',
  'nông_nghiệp_năng_lượng_môi_trường': 'Agriculture, energy and environment',
};
let rows = [], i = 0;
const $ = id => document.getElementById(id);
const dash = s => s && s.trim() ? s : '—';
const answered = r => ['industry_ok', 'job_category_ok'].filter(c => r[c].trim()).length;

function render() {
  const r = rows[i];
  $('pos').textContent = `Posting ${i + 1} of ${rows.length}`;
  $('title').textContent = r.job_title;
  $('company').textContent = dash(r.company_name);
  $('url').href = r.url;
  $('industry').textContent = dash(r.industry);
  $('nganh').textContent = dash(r.nganh_nghe);
  $('isrc').innerHTML = `<span class="src">${SOURCES[r.industry_source] || dash(r.industry_source)}</span>`;
  const cat = r.job_category;
  $('category').textContent = cat ? `${cat.replaceAll('_', ' ')}` : '— (no category)';
  if (cat && CATEGORIES_EN[cat]) $('category').insertAdjacentHTML('beforeend',
      `<div style="font-size:14px;font-weight:400;color:var(--muted)">${CATEGORIES_EN[cat]}</div>`);
  $('cattext').textContent = dash(r.job_category_text);
  $('csrc').innerHTML = `<span class="src">${SOURCES[r.job_category_source] || dash(r.job_category_source)}</span>`;
  document.querySelectorAll('.btns button').forEach(b => {
    b.classList.toggle('on', (r[b.dataset.col] || '').trim().toLowerCase() === b.dataset.v);
  });
  const done = rows.filter(r => answered(r) === 2).length;
  $('bar').style.width = `${100 * done / rows.length}%`;
  $('count').textContent = `${done} of ${rows.length} done`;
  const grid = $('grid'); grid.innerHTML = '';
  rows.forEach((r, k) => {
    const b = document.createElement('button');
    b.textContent = k + 1;
    const n = answered(r);
    if (n === 2) b.classList.add('done'); else if (n === 1) b.classList.add('half');
    if ([r.industry_ok, r.job_category_ok].some(v => v.trim().toLowerCase() === 'n')) b.classList.add('flag');
    if (k === i) b.classList.add('cur');
    b.onclick = () => { i = k; render(); };
    grid.appendChild(b);
  });
}

async function save(col, value) {
  const r = rows[i];
  r[col] = (r[col] || '').trim().toLowerCase() === value ? '' : value;   // clicking again clears it
  render();
  try {
    const res = await fetch('/answer', { method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({ index: i, column: col, value: r[col] }) });
    if (!res.ok) throw new Error(await res.text());
    $('saved').className = 'saved'; $('saved').textContent = 'Saved to CSV ✓';
    setTimeout(() => $('saved').style.opacity = 0, 1200); $('saved').style.opacity = 1;
  } catch (e) {
    $('saved').className = 'saved err'; $('saved').style.opacity = 1;
    $('saved').textContent = 'Not saved: is label_sample.py still running?';
  }
  if (answered(r) === 2 && value) setTimeout(() => { if (i < rows.length - 1) { i++; render(); } }, 250);
}

function nextOpen() {
  for (let k = 1; k <= rows.length; k++) {
    const j = (i + k) % rows.length;
    if (answered(rows[j]) < 2) { i = j; render(); return; }
  }
}

document.querySelectorAll('.btns button').forEach(b => b.onclick = () => save(b.dataset.col, b.dataset.v));
$('prev').onclick = () => { if (i > 0) { i--; render(); } };
$('next').onclick = () => { if (i < rows.length - 1) { i++; render(); } };
$('nextOpen').onclick = nextOpen;
document.addEventListener('keydown', e => {
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  const map = { '1': ['industry_ok', 'y'], '2': ['industry_ok', 'n'], '3': ['job_category_ok', 'y'], '4': ['job_category_ok', 'n'] };
  if (map[e.key]) save(...map[e.key]);
  else if (e.key === 'ArrowLeft') $('prev').click();
  else if (e.key === 'ArrowRight') $('next').click();
  else if (e.key === '0') { save('industry_ok', ''); save('job_category_ok', ''); }
});

fetch('/rows').then(r => r.json()).then(data => {
  rows = data;
  const first = rows.findIndex(r => answered(r) < 2);
  i = first === -1 ? 0 : first;
  render();
});
</script></body></html>'''


def make_handler(path):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, code, body, kind):
            data = body.encode('utf-8')
            self.send_response(code)
            self.send_header('Content-Type', f'{kind}; charset=utf-8')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == '/':
                self._send(200, PAGE, 'text/html')
            elif self.path == '/rows':
                with LOCK:
                    _, rows = read_rows(path)
                self._send(200, json.dumps(rows, ensure_ascii=False), 'application/json')
            else:
                self._send(404, 'not found', 'text/plain')

        def do_POST(self):
            if self.path != '/answer':
                return self._send(404, 'not found', 'text/plain')
            try:
                body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                column, value, index = body['column'], body['value'], int(body['index'])
                if column not in ANSWER_COLUMNS or value not in ('y', 'n', ''):
                    raise ValueError('bad answer')
                with LOCK:
                    fieldnames, rows = read_rows(path)
                    rows[index][column] = value
                    write_rows(path, fieldnames, rows)
            except (ValueError, KeyError, IndexError, TypeError) as e:
                return self._send(400, str(e), 'text/plain')
            self._send(200, 'ok', 'text/plain')

        def log_message(self, *args):  # keep the terminal quiet
            pass
    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--file', default=Path(__file__).with_name('crawl_label_sample.csv'), type=Path)
    parser.add_argument('--port', default=8765, type=int)
    parser.add_argument('--no-browser', action='store_true')
    args = parser.parse_args()
    fieldnames, _ = read_rows(args.file)
    missing = [c for c in ANSWER_COLUMNS if c not in fieldnames]
    if missing:
        raise SystemExit(f'{args.file} has no {missing} column')
    server = ThreadingHTTPServer(('127.0.0.1', args.port), make_handler(args.file.resolve()))
    url = f'http://127.0.0.1:{args.port}/'
    print(f'Labelling {args.file} at {url}  (Ctrl+C to stop; answers are saved as you go)')
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\nStopped.')


if __name__ == '__main__':
    main()
