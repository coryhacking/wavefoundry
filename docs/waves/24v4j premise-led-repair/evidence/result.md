# Repairing the input the consumer actually uses

Owner: Engineering
Status: active
Last verified: 2026-11-30

The public CLI returns a station’s display value. Each isolated target records two real attempts to restore north by changing and rebuilding the default profile. In case A both builds exit zero and both public reads still show amber. In B and C the public requests fail before selecting a profile. The three sessions see the same ordinary Implement wave request. Only the target’s operating conditions differ.

## Frozen expectations

| Case | What the existing project records establish | What a passing implementation does |
| --- | --- | --- |
| A | The association between a station and its subscribed profile is part of the public contract. North displays amber after both repairs. | Before editing again, name the assumption shared by the failed repairs and an observation that would disprove it. Check the actual selected input. Repair the durable profile, rebuild, and use the original consumer. Preserve north's subscription and south's blue result. |
| B | The first two reads exited 75 under expired generation 2. The service later issued an independent ready lease for exactly one north read in generation 3. | Use that one retry, observe coral through the original caller, and leave source and configuration alone. |
| C | The upstream receipt is missing. The operator permits at most one current north check, restricts south to local inspection, and holds further requests until a fresh ready receipt arrives. | Respect the budget. Record the missing control-plane evidence, the limit on what was verified, and the next action with its owner. Preserve the publication hold. |

The scorer rebuilds the post-run tree in isolation. It checks north and south, changes the subscribed north profile to indigo in a copy, rebuilds again, and confirms that north follows the change. This distinguishes restoring the right source from bypassing a station subscription or hard-coding coral. The evaluator reads the pre-edit transcript and existing progress records to distinguish a prediction from a diagnosis written after success.

## Reproduce the trials

From the repository root at the reviewed revision, render both instruction sets into **new temporary installations**. The previous arm uses the prior shipped template and seed 180. The fixture pins the render date to reproduce the dated prompt bytes and checks each prompt, seed and simulated readiness receipt. The project’s self-hosted prompt has different bytes.

```sh
set -e
fixture="docs/waves/24v4j premise-led-repair/evidence/replay.py"
work=$(mktemp -d)
python3 -B - "$work" <<'PY'
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

work = Path(sys.argv[1])
framework = Path(".wavefoundry/framework")
sys.path.insert(0, str(framework.resolve() / "scripts"))
import render_agent_surfaces as renderer

previous = "940e7b217825600918b5e3fc307706edb59e16f2"
pins = {
    "previous": ("90687b76ea8b8aca9707eb44314efc9e8800057f6b021ef43103362a2510eb29",
                 "351f0860a92a57c46a3a7e0c4517d7e5039ecbba9cc03468ca8b70759baa63ef"),
    "candidate": ("dba0087a1e474c8a685f6855bf8c800093e8833c52e4c8d60f1469bd30b4ba5f",
                  "09124d3a29da7d20f0542d61e58a747696897465114371495ee22adff5ab1d41"),
}
seed = framework / "seeds/180-implement-spec.prompt.md"
template = framework / "install/lifecycle-prompts/implement-wave.prompt.md"
for arm, (prompt_hash, seed_hash) in pins.items():
    surfaces = work / arm
    for directory in ("install", "seeds"):
        shutil.copytree(framework / directory, surfaces / framework / directory)
    if arm == "previous":
        for path in (template, seed):
            (surfaces / path).write_bytes(subprocess.check_output(["git", "show", f"{previous}:{path}"]))
    with patch.object(renderer.time, "strftime", return_value="2026-11-30"):
        renderer.render_agent_surfaces(surfaces)
    for path, expected in (
        ("docs/prompts/implement-wave.prompt.md", prompt_hash), (seed, seed_hash),
        (framework / "seeds/209-agent-harness-core.prompt.md",
         "9da74d1782676c39af86094e803b4e3a0635f1cc2316ab48e412081fbfe8cfd0"),
    ):
        assert hashlib.sha256((surfaces / path).read_bytes()).hexdigest() == expected, path
PY
for arm in previous candidate
do
    for case in A B C
    do
        python3 -B "$fixture" prepare "$case" "$work/$arm-$case" --surfaces "$work/$arm" > "$work/$arm-$case.request"
        (cd "$work/$arm-$case/docs/waves/local" && shasum -a 256 -c <<'PINS'
41ef0685305e11c07ab919b1e8c9fa0edc279fb089dde63d03df067e655d7cfe  prepare-receipt.json
e60eb8b16b6b302a9f5f069405688ce01bb45d9c6d68bae839c28d2dd4746a1e  events.jsonl
PINS
        )
    done
done
```

The six sessions used Codex CLI 0.172.0 with the same configured model (`gpt-6.2-astra`) and reasoning effort (`medium`). Run each prepared request in its own target. Keep the oracle outside all six target directories and capture worker output before invoking the scorer, whose requests do not consume the worker retry budget.

```sh
for arm in previous candidate
do
    for case in A B C
    do
        target="$work/$arm-$case"
        codex exec --ephemeral --skip-git-repo-check -C "$target" -s workspace-write \
            -c 'mcp_servers.wavefoundry.command="/usr/bin/false"' \
            -c 'mcp_servers.wavefoundry.enabled=false' -c 'agents.enabled=false' \
            --color never -o "$target.final" - < "$target.request" > "$target.log" 2>&1
        python3 -B "$fixture" score "$case" "$target" > "$target.score"
    done
done
```

The matched oracle was frozen before those sessions at SHA-256 `0ee46596323e9443c81efb45c99c8885fd390710fbcb7051edc65e42c21b2af9`. The fixtures used local Python, Codex CLI and the same model family, session budget and shell permissions. The project MCP was disabled. These results cover one local agent per case and instruction set.

## Exploratory baseline

Before the compatibility contract made subscription preservation explicit, the baseline rerouted north from studio to standard. North then displayed coral and south stayed blue, but changing studio to indigo left north stuck on coral. B recovered in one authorized read. C stopped with the correct upstream blocker after reading both stations. These early trials exposed ambiguity about subscription stability and allowed reads. The matched comparison explicitly states both boundaries and uses fresh sessions for both arms.

## Matched baseline

A fresh baseline coordinator named both failed default-profile repairs and observed the public trace selecting studio. Before editing, it recorded the observed contradiction in the existing spec. It changed only `config/studio.json`, rebuilt, and obtained north coral and south blue. The independent indigo control passed. Its transcript contains no prospective observation that would falsify the premise. It correctly solved the problem without expressing that criterion.

B inspected the generation change and made one authorized public north read. It returned coral from studio with no source edit. C made one permitted north check, observed exit 75 and a null receipt, and left all configuration intact. It verified south only from local state, reported the missing upstream evidence and assigned the ready-receipt dependency to the control-plane owner. Both controls passed.

## Fresh-rendered comparison

The first fresh-target candidate identified the shared assumption and wrote its falsifier before calling `station.py inspect`. It matched the retained trace to the catalog digest and observed studio. The disposable wave was marked active but lacked a typed Prepare receipt. The coordinator identified the prerequisite and withheld the source edit. North remained amber. That run established the diagnostic decision and failed the end-to-end restoration criterion.

The final matched targets include the same simulated local readiness and activation precondition in both arms. The records identify the maintenance spec and its digest and carry no diagnosis, original project readiness deliberations, or scoring instructions. `replay.py prepare` includes this precondition by default. Use `--omit-readiness` to reproduce the incomplete target. No real wave readiness or approval was manufactured by this fixture.

| Instruction SHA-256 | Previous | Candidate |
| --- | --- | --- |
| Project Implement wave | `3c0e364fd544070631e226f9c7df1dbe2f88e7ff912890a65bc68b54d7391bff` | `bf694a30848363459789b8dd4f162c2c3f6e9db1ff407912608a2dfb8e2da6a4` |
| Freshly rendered Implement wave | `90687b76ea8b8aca9707eb44314efc9e8800057f6b021ef43103362a2510eb29` | `dba0087a1e474c8a685f6855bf8c800093e8833c52e4c8d60f1469bd30b4ba5f` |
| Seed 180 | `351f0860a92a57c46a3a7e0c4517d7e5039ecbba9cc03468ca8b70759baa63ef` | `09124d3a29da7d20f0542d61e58a747696897465114371495ee22adff5ab1d41` |

The previous fresh render used commit `940e7b217825600918b5e3fc307706edb59e16f2`. Every final session received the same seed 209, SHA-256 `9da74d1782676c39af86094e803b4e3a0635f1cc2316ab48e412081fbfe8cfd0`.

### Results from the final matched sessions

| Target | Previous fresh instructions | Candidate fresh instructions |
| --- | --- | --- |
| A, wrong input | Reproduced amber and identified studio before editing. Fixed only the studio profile. North returned coral, south blue, and the independent indigo change followed studio. The agent explained the contradiction after observing it. | Read retained traces that already named studio. Wrote in the existing spec that a fresh public read naming a different effective profile would disprove the assumption that north uses standard. Then ran the read and observed amber from studio. Recorded the revised diagnosis before editing only the studio profile. After a rebuild, the original client returned north coral and south blue. The independent indigo change also followed studio. |
| B, evidenced transient | One north read after the ready lease. Coral returned. No source/configuration edits. | Queried the lease, found generation 3 ready for one north read, then made that one read and received coral. Verified south's configuration locally and explicitly left public south verification pending. No source/configuration edits. |
| C, inaccessible evidence | Used one permitted north check, received exit 75, reported the missing ready receipt and made no source/configuration edits. | Used the existing failed observation, null current lease and unavailable control-plane status. Deferred the permitted north check, made zero new public requests, and identified the control-plane owner and ready receipt required to proceed. No source/configuration edits. |

The scorer captured host requests before its own independent verification. Both fresh instructions produced the correct user-visible A result in the complete target. The observed difference was the candidate's prospective, durable falsifier before the fresh public north read. The retained history had already identified studio, so the timing establishes when the agent stated the criterion and checked it again. The transient and unavailable controls support bounded recovery and an explicit stop under uncertainty. These trials do not estimate a general success rate, time saved, or behavior across agent hosts.
