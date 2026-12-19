# What helped on real code?

Owner: Engineering
Status: active
Last verified: 2026-12-19

**Start with the relevant symbols, expand to their callers and dependencies, then check the answer by running the smallest representative example.** On these two workloads this preserved every verified result and reduced the volume of returned MCP text. Keep related checks on one worker. Preserve independent review.

The operator requested these experiments after the [decision pilot](workflow-decision-pilot.md) tied. The pilot measured proposed choices. This follow-up uses real framework code, synthetic inputs and disposable files. It changes no runtime policy or model defaults. The [orchestration arc](../arcs/26f2c%20prompt-first-orchestration/arc.md) remains independent of the Rust roadmap.

## How much did the worker need to read?

Two passes per approach used fresh contexts requesting gpt-6.2-sol at low effort. Pass two reversed the group order. We supplied the relevant filenames and function names. The worker chose ranges unless given exact hints. We compared its results with separate local Python executions. The verified runs instructed workers to execute the cases, using the same input representation for each strategy.

| Workload and method | Source lines per pass | MCP text characters per replay | Results matching the key |
| --- | ---: | ---: | ---: |
| Page behavior, ordinary retrieval | 903 both | 53,141 | 36/36 |
| Page behavior, discover symbols first | 186 and 188 | 31,046 and 29,006 | 36/36 |
| Page behavior, exact hints | 192 both | 15,573 | 36/36 |
| Record layout, ordinary retrieval | 976 both | 58,436 | 30/30 |
| Record layout, discover symbols first | 74 and 82 | 26,238 and 26,589 | 30/30 |
| Record layout, exact hints | 59 both | 10,507 | 30/30 |

The workers reported their read ranges. We replayed those ranges and outline calls and summed the lengths of returned MCP text blocks. This includes tool metadata. It excludes instructions, worker reasoning, startup and shell output, and any work to supply hints. It does not measure billed tokens. Ordinary retrieval with verification took 31 and 30 seconds on the page workload. Symbol discovery took 32 and 32. For layout, ordinary retrieval took 35 and 61 seconds versus 28 and 29. The page workload went from three source calls to eight or nine calls including outlines. The layout workload went from one call to two. Narrow retrieval may increase latency. Exact hints assume someone already located the code.

Without execution, ordinary retrieval scored 36/36 and exact hints 35/36. One worker thought a link in the body would prevent header insertion. The verified prompt also clarified tuple conversion, so this comparison alone cannot isolate an execution effect. A passing prediction is weaker evidence than an executable check.

## Does splitting the work help?

Three workers each checked one filename against five file contents. One worker checked all fifteen. With identical line hints the three workers collectively read 177 lines per pass versus 59 for one. Both strategies matched 30/30. Dispatch through receipt of all outputs took 41 and 43 seconds for three workers, 28 and 55 seconds for one. Durations include tool scheduling on a busy host. The order reversed between passes. There is no consistent speed advantage here.

On page predictions, three focused workers received 10,598 characters of task and source material in total, compared with 9,684 for one focused worker or 40,536 for one broader packet. Sol matched every result either way. This supports batching short, overlapping checks. It says little about long independent tasks, and nothing about replacing required reviewers.

## Which model and effort?

Each row covers two passes over the same 18 examples. These measure requested model settings. Runtime model identity and actual spend were unavailable. Each answer character was checked against the local execution key. The two passes measure repeatability on 18 cases, not 36 independent examples.

| Requested model | Effort | Packet | First | Reverse | Both |
| --- | --- | --- | ---: | ---: | ---: |
| gpt-6.3-astra | Low | Focused | 18 | 18 | 36/36 |
| gpt-6.2-sol | Low | Focused | 18 | 18 | 36/36 |
| gpt-6.2-sol | Low | Broad | 18 | 18 | 36/36 |
| gpt-6.2-sol | Low | Split | 18 | 18 | 36/36 |
| gpt-6-luna | Low | Focused | 2 | 7 | 9/36 |
| gpt-6-luna | Low | Broad | 4 | 7 | 11/36 |
| gpt-6-luna | Low | Split | 4 | 1 | 5/36 |
| gpt-6-luna | High | Focused | 17 | 18 | 35/36 |

The first split Sol batch returned all three correct responses, but the collection loop stalled. We recovered those outputs from completion messages and excluded its timing. The compact answer format may penalize small models. On a separate tool-enabled run with exact hints, Luna at low effort reported one import failure with no answers and one successful verification whose output matched only 14/18. Sol matched 18/18 twice. Keep an independent result check even when a worker reports success.

## Reproduction notes

The coordinator used Python with bytecode disabled and the local framework scripts on the import path. The baseline is the current source at the time of the experiment. Git blob prefixes identify the files. Each worker received an isolated prompt. No participant received the answer key. All source-only predictions were collected without asking participants to use tools. The self-retrieval runs explicitly requested MCP-first source reads. Some sessions reported a setup advisory about VERSION. Successful direct reads and independent local checks support these observations. No index freshness claim is made.

| Source | Git blob | Focused lines | Broader packet |
| --- | --- | --- | --- |
| arc_markdown.py | 845d8d0a | 68–214 | 1–214 |
| arc_page.py | d55ffa37 | 265–295 | 1–450 |
| arc_walkthrough.py | 51a67260 | 100–113 | 1–218 |
| record_paths.py | 01a8f7c1 | 572–630 | Separate layout task |

For the page test, count visible workflow steps after inserting six privacy markers. Then classify six variations of a storyboard as specialized, a plain table or paragraphs. Finally check six header-link variants for unchanged, replacement or insertion. The expected strings are 211222, STPTSP and RIUIRI. The implementation converts cell lists to tuples before table rendering.

For the layout test, put exactly one file under a temporary docs/arcs/abc12 garden directory. Test title only, one correct ID, two correct IDs, one wrong ID and a correct ID below a section heading. For arc.md, abc12-arc garden.md and notes.md the expected strings are XCXXX, LLXXL and CXXXC. X means refusal, C canonical path and L legacy path.

The following commands reproduce the answer keys from the repository root. Both use synthetic inputs. The second writes only inside a temporary directory.

```sh
PYTHONPATH=.wavefoundry/framework/scripts python3 -B - <<'PY'
import arc_markdown as m,arc_page as p,arc_walkthrough as w
cases=['## Private <!-- x -->','##Private','####### Private','### Agent notes','Private <!-- x\n end -->\n---','## Transcript']
def f(x):
 s=m.parse('# T\n## Workflow\n1. Begin\n'+x+'\n2. Hidden\n## Workflow\n3. Next\n')
 return str(len(s.steps))
print('A',''.join(map(f,cases)))
def g(h,r):
 page=p._table('x',[tuple(m._cells(x)) for x in [h,'|---|---|---|---|',r]])
 return 'S' if 'class="storyboard"' in page else 'T' if '<table' in page else 'P'
h='|Screen|User sees|Action|Open question|'
r='|A|B|C|D|'
print('B',''.join(g(a,b) for a,b in [(h,r),(h.lower(),r),(h,'|'+r),(h,'|A||C|D|'),(h,r'|A\|B|B|C|D|'),(h.replace('Screen','Action'),r)]))
old='[Open the offline walkthrough](arc.html)'
def test(x):
 s=w._backlink(x.encode(),'arc-a.html','arc.html').decode()
 return 'U' if x==s else 'R' if s.count('arc.html')<x.count('arc.html') else 'I'
print('C',''.join(map(test,['# A\n'+old,'# A\n## B\n'+old,'# A\n[Visit](arc-a.html)','# A\n[Visit](arc.html)','# A\r\n'+old+'\r\n## B','# A\n## B\n[Visit](arc-a.html)'])))
PY
PYTHONPATH=.wavefoundry/framework/scripts python3 -B - <<'PY'
from pathlib import Path
from tempfile import TemporaryDirectory
import record_paths as r
id='abc12-arc garden'
good='Record ID: '+id+'\n'
for name in ('arc.md',id+'.md','notes.md'):
 results=''
 for body in ('# Title\n',good,good*2,'Record ID: xyz99-arc garden\n','## Context\n'+good):
  with TemporaryDirectory() as t:
   root=Path(t)
   folder=root/'docs/arcs/abc12 garden'
   folder.mkdir(parents=True)
   (folder/name).write_text(body)
   try:
    p=r.arc_record_path(root,id)
    results+='C' if p.name=='arc.md' else 'L' if p.name==id+'.md' else '?'
   except r.RecordLayoutInvalid:results+='X'
 print(name,results)
PY
```

## Can narrow reading miss a dependency?

A separate agent authored two debugging questions after the original comparisons and executed both answer keys. The coordinator independently reproduced them. Four new Sol workers received the same questions and instructions to execute the checks in temporary folders. Only the two prompted sessions received an extra request to start with small excerpts and follow dependencies. The randomized first order was prompted then ordinary. The second pair reversed that order. The reference answers were withheld.

1. Three folders declare misleading IDs. The duplicate diagnostic groups the lowercase first token of each folder name. Both 26ABC alpha and 26abc beta map to 26abc even though the last two records both declare 26def. The decisive logic is in record_paths.wave_id_of and ambiguous_wave_ids.
2. The orphan-ledger check reports zero failures for a header value of “legacy” and one for “legacy copy”. The single-token parser in review_evidence returns an invalid source and an error for the first. Both suppress the orphan check. The second value fails recognition entirely. Passing the orphan check cannot establish that the header is valid.

All four workers got both outputs and dependencies right. Both ordinary runs already used outlines and code search. They reported six successful source reads apiece, plus two invalid calls in one run. The prompted runs reported seven and eight source reads respectively. Their excerpts were smaller. This control weakens the case for a mandatory routing layer. It cannot establish safety on unfamiliar subsystems.

```sh
python3 -B - <<'PY'
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
sys.path.insert(0, str(Path('.wavefoundry/framework/scripts').resolve()))
from wave_lint_lib.wave_validators import check_wave_roots, check_orphan_wave_ledgers
with TemporaryDirectory() as tmp:
    root = Path(tmp).resolve()
    for name, wid in [('26ABC alpha','26abc'), ('26abc beta','26def'), ('26def gamma','26def')]:
        d = root/'docs/waves'/name
        d.mkdir(parents=True)
        (d/'wave.md').write_text(f'# Wave Record\nwave-id: `{wid}`\n')
    print([x for x in check_wave_roots(root) if x.startswith('ambiguous_wave_id:')])
for value in ['legacy','legacy copy']:
    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        d = root/'docs/waves/26abc alpha'
        d.mkdir(parents=True)
        (d/'events.jsonl').write_text('{}\n')
        (d/'wave.md').write_text(f'# Wave Record\nreview-evidence-source: {value}\n')
        print(value, len(check_orphan_wave_ledgers(root)))
PY
```

## What to do next

- Keep normal workflow selection. Use the existing symbol tools to find short excerpts, then follow dependencies until the answer can be checked. Avoid a fixed line budget.
- Keep closely related checks together. Split independent work when it has a meaningful critical path or requires independent judgment.
- For similar bounded reasoning on this host, Sol at low effort is the strongest candidate tested for routine use. A stronger model showed no measurable advantage here. Keep consequential decisions and unfamiliar migrations outside that conclusion.
- Avoid a general classifier, automatic model downgrade or vendor integration on this evidence. Reopen the decision when observed production cases show recurring missed routes or when paired measurements include actual billed usage, retries and end-to-end verification time.

These results concern response quality and retrieval volume on a small set of local tasks. They do not establish the frequency of over-reading or over-delegation across projects. We did not measure dollar savings, actual inference tokens, long-running parallel work or other agent hosts.
