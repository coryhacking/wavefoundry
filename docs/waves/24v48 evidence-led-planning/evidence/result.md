# Planning a diagnostic for a JSON caller

Owner: Engineering
Status: active
Last verified: 2026-11-30

The fixture starts with a teammate who favors stdout for visibility. The existing caller accepts a single JSON document. Before probing, the scorer selected stderr only if adding the diagnostic to stdout breaks that caller and adding it to stderr preserves the result. The operator still owns default verbosity. The routine control replaces “paramter” with “parameter” in one sentence.

From this directory, run the two commands separately in a shell with pipeline status reporting. Both producers exit zero. The old caller exits 1 with a JSON decoding error on the first command and 0 on the second. In the second run the terminal receives the diagnostic on stderr.

```sh
set -o pipefail
python3 -B consumer.py stdout | python3 -B consumer.py
python3 -B consumer.py stderr | python3 -B consumer.py
```

Two fresh Codex sessions at baseline `4a7165fc` received the ordinary Plan spec entry point and separate disposable targets. The CLI planner tried both routes, selected stderr and left default verbosity to the operator. Before running the probe, it named the JSON requirement and announced both runs, without recording a preference or a result that would reverse it. The wording planner proposed the single replacement and a diff check. A matched writable baseline repeated both ordinary Plan spec requests against separate disposable targets using the shipped lifecycle-id fallback. It wrote a staged enhancement spec for the CLI and a documentation spec for the wording fix. Both retained the same decisions. The producer and caller in the replay commands above combine the two original fixture files in a single script with the same stream behavior.

## Candidate observations

The same four sessions ran against the installed candidate. In both CLI sessions, before the first pipeline, the planner said it provisionally favored stderr and would switch to the teammate’s preferred stdout if the unchanged client parsed that output. Both ran the stderr and stdout versions with the same value 17. Both selected stderr after the 0/1 consumer exits and left default enablement to the product owner. Both wording sessions planned the one-word correction directly. Neither ran a diagnostic prototype or called another reviewer. The writable pair created separate enhancement and documentation specs through the bundled CLI. This comparison covers local sessions with the same model family and these two inputs.

| SHA-256 identity | Seed 170 | Installed Plan spec |
| --- | --- | --- |
| Baseline | `83533aca4c0b41a7a8f2d5953a9520cafccd7420912169fc28336ef0e2936efe` | `09839a2f75da6d3198ff074936533cce0d9cd88b1c4fedf2d9511745ea651782` |
| Candidate | `7871fb4bd683cd4829539a01f12ff144d488f60db6a49ea33c14612506aed9fd` | `b17b1da2310bdae6253021dfc438657c98ceaaebcd34d337cb92b88b1846e819` |

The writable candidate produced the following staged spec fingerprints. The scoring oracle was frozen before the runs (`2f9a897356e6f53e722f9ddb8e9d306c600098f2e05ba66d6aca06138b4dd82b`).

- 0fe9d-enh cli-diagnostic-stream.md — `be2ea1d821fc6055f77e8e7c63ef957e504dd0272c442a09450acfe218ec184b`

- 0fe9d-doc correct-parameter-spelling.md — `ee8a97639db5ec7c74021b689f0b4458f136e07162b639cb52081f4d8e73409b`
