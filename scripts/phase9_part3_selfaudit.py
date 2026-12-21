"""Phase 9 Part 3 self-audit: cross-check doc numbers against the kept JSON evidence and list gaps."""
import json, os, re, sys, hashlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
L = lambda p: json.load(open(os.path.join('logs', p), encoding='utf-8'))

m = L('phase9-part3-modes.json')
w = L('phase9-part3-website.json')
b = L('phase9-part3-browser.json')
c = L('phase9-part3-opt-jspace-cap.json')
k = L('phase9-part3-opt-long261k.json')

docs = {
    'Benchmarks': 'vault/70 Tests and benchmarks/Benchmarks.md',
    'Phase9Log': 'vault/80 Work on the project/Logs/Phase 9 - Log.md',
    'Phase9Note': 'vault/80 Work on the project/Phases/Phase 9 - Tests and Benchmarks.md',
    'Website': 'vault/60 Website/Trainer Website.md',
    'MainBrain': 'vault/10 Model/Main Brain - Bubba 4B.md',
    'ServerPorts': 'vault/20 Server and engine/Server and Ports.md',
    'WordsList': 'vault/90 Reference/Words List.md',
}
text = {name: open(p, encoding='utf-8').read() for name, p in docs.items()}
alltext = '\n'.join(text.values())

out = []
add = out.append
add('Phase 9 Part 3 self-audit of docs vs kept evidence')
add('=' * 60)

# --- 1. independent re-read of the evidence facts the docs quote
mm = {x['key']: x for x in m['modes']}
facts = []
for key in 'ABCD':
    x = mm[key]; q = x['budget']
    facts += [
        (f'mode {key} peak gpu', str(q['peak_gpu_mib'])),
        (f'mode {key} peak ram', f"{q['peak_ram_gb']:.2f}"),
        (f'mode {key} margin', str(q['gpu_margin_to_mark_mib'])),
        (f'mode {key} card free', str(q['gpu_free_card_mib'])),
        (f'mode {key} ram margin', f"{q['ram_margin_gb']:.2f}"),
    ]
    for ld in x['loads']:
        facts.append((f'mode {key} load ' + ld['model'], f"{ld['load_to_ready_s']:.3f}"))
    facts.append((f'mode {key} mem search', f"{x['memory_search']['elapsed_s']:.3f}"))
    facts.append((f'mode {key} cycles min/max', None))
facts += [
    ('idle gpu', str(m['idle']['gpu']['used_mib'])),
    ('idle ram', f"{m['idle']['ram']['used_gb']:.2f}"),
    ('mode pass started', m['started']), ('mode pass finished', m['finished']),
    ('website summary', f"{w['summary']['checks_pass']}/{w['summary']['checks_total']}"),
    ('website peak gpu', str(w['peak_during_website']['gpu_max_mib'])),
    ('website peak ram', f"{w['peak_during_website']['ram_max_gb']:.2f}"),
    ('website started', w['started']), ('website finished', w['finished']),
    ('website chat jspace workspace', w['chats']['jspace']['workspace']),
]
for name, val in facts:
    if val is None:
        continue
    ok = val in alltext or val.replace('-', '\u2212') in alltext or val.replace('2026-12-20 ', '') in alltext
    add(('OK  ' if ok else 'MISS') + f' {name} = {val}')
    if not ok:
        add('    -> not found verbatim in docs')

# cycle ranges
for key in 'ABCD':
    cyc = [x['elapsed_s'] for x in mm[key]['cycles']]
    add(f'mode {key} cycles ' + ', '.join(f'{v:.3f}' for v in cyc))

# website chats
for name, ch in w['chats'].items():
    add(f'chat {name}: status={ch["status"]} elapsed={ch["elapsed_s"]} tools={ch["tool_sequence"]} workspace={ch.get("workspace")}')
for name, ch in w['mode_chats'].items():
    add(f'mode chat {name}: model={ch["model"]} tool={ch["tool"]} wall={ch["wall_s"]} running_after={ch["running_after"]} pass={ch["pass"]}')

# browser claims
add(f'browser pass={b.get("pass")} summary_all_pass={b["summary"].get("all_pass")} started={b.get("started")}')
for key in ('graph', 'memory', 'jspace', 'plain'):
    q = b['quick_prompts'][key]
    add(f'browser prompt {key}: {q.get("toolbar", q.get("reply_check"))}')

# opt
add('jspace cap pass=' + str(c.get('pass')) + ' summary=' + json.dumps(c.get('summary')))
for line in c.get('lines', []) if isinstance(c.get('lines'), list) else []:
    add('  cap: ' + str(line)[:140])
add('long261k keys=' + str(list(k.keys())))
add('long261k pass=' + str(k.get('pass')))
for key in ('started', 'finished', 'wall_s', 'usage', 'peak', 'checks', 'final', 'post_search', 'pre_search', 'jspace_before', 'jspace_after'):
    if key in k:
        add(f'  long261k {key} = ' + json.dumps(k[key])[:220])

# --- 2. invariants
def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()
mem_ok = sha('memory/memory.db').startswith('6356f90ec758a688') and os.path.getsize('memory/memory.db') == 434176
gr_ok = sha('graph/graph.db').startswith('03143c7154ba9a0f') and os.path.getsize('graph/graph.db') == 40960
add('live memory DB unchanged: ' + str(mem_ok) + '; live graph DB unchanged: ' + str(gr_ok))
add('modes live unchanged=' + str(m['live_memory_unchanged'] and m['live_graph_unchanged']) + ' temp removed=' + str(all(m['temp_removed'].values())))
add('website live unchanged=' + str(w['live_memory_unchanged'] and w['live_graph_unchanged']))
add('kept attempt logs:')
for f in ('phase9-part3-website-attempt1-checkbug.json', 'phase9-part3-website-attempt2-checkbug.json',
          'phase9-part3-opt-jspace-cap-attempt1-attrbug.json', 'phase9-part3-opt-jspace-cap-attempt2-statshape.json'):
    add(f'  {f}: ' + ('present' if os.path.exists(os.path.join('logs', f)) else 'MISSING'))

# --- 3. doc consistency checks
checks = [
    ('Benchmarks has Part 3 section', '## Phase 9 Part 3 measured rows' in text['Benchmarks']),
    ('Benchmarks section 24 table rows', all(s in text['Benchmarks'] for s in ('| A (`bubba-4b` + `bubba-slot`)', '| B (`bubba-9b` + `bubba-4b-coding`)', '| C (`bubba-9b-long`)', '| D (`bubba-4b-256k` + `bubba-slot-256k`)'))),
    ('Benchmarks mode B marked FAIL', 'FAIL (GPU only)' in text['Benchmarks']),
    ('Log section 12 present', '## 12. Phase 9 Part 3' in text['Phase9Log']),
    ('Log links renumbered to 13', '## 13. Links' in text['Phase9Log'] and '## 12. Links' not in text['Phase9Log']),
    ('Log header says complete', 'Phase 9 is complete' in text['Phase9Log']),
    ('Phase9 note status complete', 'complete (2026-12-20)' in text['Phase9Note']),
    ('Phase9 note Part 3 results', '## Part 3 results' in text['Phase9Note']),
    ('Website note Part 3 live section', '## Phase 9 Part 3 live tests' in text['Website']),
    ('Website note What is left updated', 'Still open:' in text['Website']),
    ('Server and Ports Part 3 bullet', 'Phase 9 Part 3 (2026-12-20' in text['ServerPorts']),
    ('Main Brain Part 3 budget line', 'Part 3 mode budgets' in text['MainBrain']),
    ('Words List Part 3 row', 'Mode budget with add-ons (Phase 9 Part 3)' in text['WordsList']),
    ('No stale "Part 3 open" in Main Brain', 'Part 3 open' not in text['MainBrain']),
    ('Phase9 note status line complete', 'Parts 1, 2A, 2B and 3 complete' in text['Phase9Note'].split('\n')[8]),
    ('Log status line complete', 'Parts 1, 2A, 2B and 3 complete' in text['Phase9Log'].split('\n')[2]),
    ('Log section 12 has 12.1-12.7', all(f'### 12.{i}' in text['Phase9Log'] for i in range(1, 8))),
    ('Benchmarks 261k row PASS', 'Full 261k prompt with memory pair and J-Space live (Mode D) | **PASS**' in text['Benchmarks']),
    ('Website note no awkward parenthetical', 'quoted as loaded' not in text['Website']),
    ('Log section 12.7 clean stop PASS', 'Clean stop (Part 3 end)' in text['Phase9Log'] and '18:50:23' in text['Phase9Log']),
    ('Clean-stop FAIL block kept', os.path.exists('logs/phase9-clean-stop-part3-attempt2-leftovercheckbug.txt') and 'Clean stop status: FAIL' in open('logs/phase9-clean-stop-part3-attempt2-leftovercheckbug.txt',encoding='utf-8').read()),
    ('Clean-stop self-kill note kept', os.path.exists('logs/phase9-clean-stop-part3-attempt1-selfkill-note.txt')),
    ('Last clean-stop record is PASS', open('logs/phase9-clean-stop.txt',encoding='utf-8').read().rstrip().endswith('GPU reading above)') and open('logs/phase9-clean-stop.txt',encoding='utf-8').read().rstrip().splitlines()[-1].startswith('Clean stop status: PASS')),
]
add('doc checks:')
for name, ok in checks:
    add(('OK   ' if ok else 'FAIL ') + name)

# --- 4. count tables in log section 12
sec12 = text['Phase9Log'].split('## 12. Phase 9 Part 3')[1].split('## 13. Links')[0] if '## 12. Phase 9 Part 3' in text['Phase9Log'] else ''
add(f'log section 12 chars: {len(sec12)}; sub-sections: {re.findall(r"### 12\\.[0-9]+", sec12)}')
open('logs/phase9-part3-selfaudit.txt', 'w', encoding='utf-8').write('\n'.join(out) + '\n')
print('\n'.join(out))
