# Scanner preview with a v1.57.0 installed caller

Owner: Engineering
Status: active
Last verified: 2026-12-01

The original installed v1.57.0 upgrade runner accepted valid rules when it staged the corrected 1.58.0 payload. The Windows path-semantics probe reproduced the original failure without changing the installed caller. Both the old runner and the incoming archive's separately invoked public dry-run passed on macOS. Waveforge's Windows 11/Python 3.14 observation is an operator report. This upstream trial ran on Darwin with Python 3.14.8 and did not run a native Windows or Waveforge binary.

## Inputs and failure boundary

- The locally available release ZIP `wavefoundry-1.57.0.q6t4.zip` had SHA-256 `c766b25d39a10e0979af59bf1e34522aa51c1899677d78f1efe9d7c297f27120`. Its upgrade runner, scanner dispatcher, secrets validators, lifecycle ID module and virtual-environment bootstrap matched tag `v1.57.0` at `ff63621e26f06066947d05e49d438efabd50e898`.
- The ordinary public pack builder produced the local candidate `wavefoundry-1.58.0.q79m.zip`, SHA-256 `793f314adb4b084c0c6c30d87763d063d2fbd3dcd94472b49e4994b2372a1ad4`. It ran in a disposable copy of the working framework using `--version 1.58.0 --output OUT --skip-docs-gate --skip-manifest-update`. The source release candidate was neither tagged nor published in this trial.
- The v1.57.0 upgrade calls its own `_check_project_scan_rules`. The installed `scanner_upgrade.inspect_project_rules` stages the incoming scripts, scanner data and project rules, then invokes its own file with `sys.executable -I -B`. That file imports the **incoming** scanner dependencies from the private staging directory. The old child trace reached incoming `secrets_validators.py:25` → `lifecycle_id.py:32` → `venv_bootstrap.activate_tool_venv` → `tool_venv_base().expanduser()`. The preview needs to validate rules; it has no finding ID to allocate. The candidate defers lifecycle initialization to the actual finding-ID allocator.

## Independent path and isolation checks

Run [probe_preview.py](probe_preview.py) as `python3 -B probe_preview.py CALLER_ROOT INCOMING_ZIP --home profile` using trusted, checksum-verified inputs. Repeat with `--home drive` and `--home none`. The fixture invokes the actual scanner dispatcher and child on the host. On POSIX it substitutes Python's Windows `ntpath.expanduser` for tilde expansion in the isolated validator and selects the Windows branch of the environment allowlist. The staged parser and its scanner worker execute normally. This models home resolution; it cannot validate Windows process creation, runtime libraries or ACLs.

| Installed dispatcher | Incoming scanner | Profile, drive/path, no home |
| --- | --- | --- |
| v1.57.0 | v1.57.0 | All three returned `incomplete / incoming_validator_unavailable` |
| v1.57.0 | candidate | All three returned `compatible` |
| Candidate | candidate | All three returned `compatible` |

The parent supplied synthetic profile, drive/path, Python-path, credential and upstream/downstream virtual-environment variables. For those Windows trials the validator received only the present `LANG` and `SystemRoot` keys. Neither virtual-environment override reached the child. A `--platform posix` control passed with only `LANG`. A `--rules absent` control returned `not_applicable` without starting a child. The independent probe also checked exact project-rule bytes before and after each call. Run `--rules invalid --gate` for incompatible rules and `--failed-child --gate` for the incomplete-process diagnostic and stderr-marker check.

## Public archive and installed-runner checks

Each case started with the actual v1.57.0 framework extracted from the verified ZIP in a fresh disposable project, a retained findings marker and project policy where applicable. The normal policy specified one required false-positive confirmation. For each case the scorer hashed **every** file before and after the public command. Successful previews created only the documented seed and extension preview logs. No scan policy, finding, installed framework, or upgrade checkpoint changed.

| Public preview against old installed state | Exit and observable result |
| --- | --- |
| Installed v1.57.0 `upgrade_wavefoundry.py --root TARGET --pack CANDIDATE --dry-run`, valid TOML | 0; installed caller accepted the incoming validation |
| `python3 -I CANDIDATE --root TARGET --dry-run --confirm-hosts-stopped`, valid TOML | 0; archive reported `incoming_runner_ready`, feature exit 0 |
| Same archive entry, no project scan rules | 0; normal preview continued |
| Same archive entry, malformed TOML | 3; `scan_rules_incompatible / project_rules_parse_error`, guidance to review unsupported project rules; zero file changes |
| Same archive entry, unreadable-by-policy oversized rules | 3; `scan_rules_validation_incomplete / project_rules_unreadable_or_oversized`, guidance to check package/runtime and readable stable input; zero file changes |
| Same archive entry, renamed-only `.waveforge/framework` fixture | 2 before adoption; missing `.wavefoundry/framework/VERSION`; zero file changes |

A separate deliberately broken **test-only** ZIP was built from the same source with its staged scanner import made unavailable. The test module wrote a synthetic diagnostic marker to stderr and raised an exception. Its ZIP digest was `90c9534edb0d2ffd5a92d809723e05447e15e3e70ab2d4a06a968e2f265fad72`; it has no distribution use. The same public archive preview against valid project rules refused with exit 3, `scan_rules_validation_incomplete / incoming_validator_unavailable`, and the package/runtime/readability recovery message. The operator output omitted the marker. Comparing every target file found zero changes.

## Delivery-review repair and calibration

The preceding tables and public commands were rerun against the final build. The intermediate build `1.58.0+q79j` (SHA-256 `c57e65e01eb0f2a63d4dde72104913cf1b65352e22c38b59e49a8f95bb2072d3`) passed the home-resolution checks but failed two later controls. The comparison below used the old released target, identical valid project rules and the same benign child signals for both builds. We observed the scanner's typed return and the upgrade runner's full dry-run output. Only the explicitly chosen worker operation or child response was substituted. The parser and other operations ran normally. Every refusal left target files byte-identical.

| Control | Intermediate build | Final build |
| --- | --- | --- |
| Normal valid rules | Four TOML parses, then configure; compatible | Two TOML parses, then configure; compatible |
| Timeout on third TOML parse | Refused as unsupported merged configuration, incorrectly assigning blame to the rules | No third parse was attempted; validation completed. The two parsed documents were reused. |
| Timeout on first parse, second parse, or configure | The first two cuts were already classified as incomplete | Each executed cut produced `incomplete`, public exit 3, `scan_rules_validation_incomplete` and `worker_timeout`. The response recommended checking validation availability. |
| Known worker failure with extra top-level/issue text, including file/field/rule overrides | The benign marker reached the typed and CLI surfaces | Typed response retained only canonical `docs/scan-rules.toml`, field `$` and `worker_timeout`; CLI printed the fixed reason. No marker on either surface. |
| Unknown string reason, or reason supplied as an object | Marker reached both surfaces | Both stayed incomplete with generic `validation_unavailable`, exit 3, and no marker. |
| Valid bounded filter-location control with unrelated child text | Returned the expected unsupported judgment but carried the extra text | Typed issue retained the `filter` field and `fixture-rule` ID; CLI printed only `invalid_expression_syntax`. The marker was absent. |

The recalibration involved a real worker timeout injection and separately shaped, synthetic child results. The independent broken-archive check above exercised another unavailable-validator path through the packaged executable itself. The v1.57 installed runner can reach the corrected validation dependency, but it retains its own earlier operator wording. Use the incoming archive's documented entry to see the repaired diagnostics before adoption. The corresponding repeatable project regression suite is `python3 -B -m unittest discover -s .wavefoundry/framework/scripts/tests -p test_scanner_upgrade.py`.

## Native field confirmation

For a **verified stock upstream** archive, stop the target's dashboard and attached hosts. On an x64 Windows system, first verify the supplied release checksum using `Get-FileHash -Algorithm SHA256 -LiteralPath $archive`, then run `python3 -I $archive --root $target --dry-run --confirm-hosts-stopped` on a disposable old-version target. Record Python/OS version, both artifact identities, exit code, sanitized diagnosis and the protected rules and findings hashes before and after. Check both a valid rules file and an independently malformed control. Preview confirmation concerns the named disposable target. The hash above identifies a local candidate, not a published checksum.

A distribution that uses `.waveforge/framework` and `WAVEFORGE_TOOL_VENV` must test its own trusted archive and public preview entry in the matching renamed layout. The stock runner required the stock path in the explicit negative control. Preserve the child isolation, scanner gate, local rules and findings in that downstream test. This session had no native Windows host, configured Windows CI job or authorized downstream checkout. Publication, applying the upgrade and field recovery remain outside these results.
