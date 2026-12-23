"""Wave 1p517: bespoke static-shape ONNX embedder, provider-conditional precision (1p935).

Why this exists: fastembed feeds onnxruntime a DYNAMIC-shape graph, which CoreML cannot
accelerate — it falls back to CPU (the GPU sits idle). Pinning the model's input dims to a
fixed ``(32, 512)`` lets CoreML compile an FP16 MLProgram that runs on the GPU. Model-set v2
uses Arctic S for both semantic layers and reuses one instance when both selectors participate.

ADR `1p92d` (wave 1p935): a GPU machine runs this module's **FP16** clean export; a CPU-bound
machine runs its **INT8** clean export one row at a time on the dynamic CPU graph — instead of
falling back to the fastembed-resident full-precision model. Pooling is **CLS** ([:, 0]) +
L2-normalize for both precisions — matching fastembed exactly (verified cos = 1.0000; mean-pooling
was 0.88–0.95 and would corrupt the index). The CoreML ``ModelCacheDirectory`` option applies only
on the GPU path so the ~compile is paid once and persisted across processes.

``make_embedder`` only returns ``None`` (→ caller falls back to fastembed) when neither a GPU
offload nor an INT8-CPU clean-export source is available for the requested model.
"""
from __future__ import annotations

import glob
import hashlib
import os

os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
import re
import stat
import sys
import tempfile
from pathlib import Path
from typing import Iterable, Iterator, Optional

import subprocess_util
from setup_index import ModelDownloadDeadline
import venv_bootstrap  # stdlib-only; onnxruntime telemetry off (change 1z8or)

STATIC_BATCH = 32
# Wave 1p66v: the reranker's static batch is decoupled from the embedder's. The embedder
# bulk-processes many chunks at index time; the cross-encoder reranker
# scores a query-time pool that maxes at the code_ask candidate ceiling (AGENT_CANDIDATE_MAX
# = 40). Benchmarked {24,32,40} × pool {24,32,40} on M2 Max CoreML — 40 wins decisively
# (single pass at ~107ms for ANY pool ≤ 40), because the moment a smaller batch is exceeded
# by the pool it pays a second forward pass (~255–295ms) that dwarfs the padding it saves;
# 40 also beats the old shared 64 (~167ms — 64 pads 40→64, more wasted rows). So size the
# GPU reranker batch to exactly cover the ceiling in one pass. CPU INT8 instead scores each
# passage independently, because its activation quantization depends on batch peers. The GPU
# static-graph cache key includes the batch dim, so changing this builds its own cached graph.
RERANK_STATIC_BATCH = 40
STATIC_SEQ = 512

COREML_PROVIDER = "CoreMLExecutionProvider"
CUDA_PROVIDER = "CUDAExecutionProvider"
ROCM_PROVIDER = "ROCMExecutionProvider"      # AMD GPUs
DML_PROVIDER = "DmlExecutionProvider"        # DirectML (Windows: NVIDIA/AMD/Intel)
SETUP_SELECTED_ENV = "WAVEFOUNDRY_EMBED_PROVIDER_SELECTED"
REQUESTED_PROVIDER_ENV = "WAVEFOUNDRY_EMBED_PROVIDER"
# GPU providers we attempt, in preference order. CoreML needs the MLProgram/cache options below;
# every other GPU EP (CUDA/ROCm/DirectML) takes the provider name with default options. The
# static-shape pin + the ``offloads_to_gpu`` probe make this self-protecting: a provider that isn't
# installed, or doesn't actually offload the graph, degrades to ``None`` (fastembed / no rerank).
GPU_PROVIDERS = (COREML_PROVIDER, CUDA_PROVIDER, ROCM_PROVIDER, DML_PROVIDER)

_HOME = Path.home() / ".wavefoundry"
_ONNX_CACHE = _HOME / "cache" / "onnx"
_COREML_CACHE = _HOME / "cache" / "coreml"

# fastembed downloads some models under a different repo dir than the public model ID
# (mirrors setup_index._MODEL_CACHE_DIR_ALIASES — keep in sync).
_MODEL_CACHE_DIR_ALIASES: dict[str, tuple[str, ...]] = {
    "Snowflake/snowflake-arctic-embed-s": ("snowflake/snowflake-arctic-embed-s",),
}

# Some models' fastembed-resident ONNX is CoreML-HOSTILE: it's a heavily-optimized graph with
# ``com.microsoft`` contrib fused ops (Attention / SkipLayerNormalization / FastGelu) that the
# CoreML EP cannot run, so it shatters into dozens of CPU partitions. A clean transformers.js
# export (decomposed standard ops) runs as a
# single CoreML partition on the GPU. Maps model → (hf_repo, onnx_file, tokenizer_file). The
# clean export's vectors are cos = 1.0 vs fastembed (same weights, CLS pooling).
CLEAN_ONNX_SOURCES: dict[str, tuple[str, str, str]] = {
    # Snowflake's own clean export publishes both FP16 GPU and INT8 CPU graphs.
    "Snowflake/snowflake-arctic-embed-s": ("Snowflake/snowflake-arctic-embed-s", "onnx/model_fp16.onnx", "tokenizer.json"),
    # 1p52p: the cross-encoder reranker (GPU FP16 / CPU INT8 — see _resolve_reranker_cpu_files). The active reranker is
    # ``ms-marco-MiniLM-L-6-v2`` (6-layer, 22M) via its Xenova FP16 export — chosen over the SOTA-but-
    # heavy ``bge-reranker-base`` (278M) after a head-to-head: ms-marco-L6 won known-answer recall
    # (mean rank 1.07 vs 1.67), runs ~4-5x faster (~380ms vs ~1650ms/query), uses ~8x less memory
    # (0.77 GB vs 6.3 GB RSS), and — unlike bge — the CoreML ``ModelCacheDirectory`` actually
    # accelerates restarts (3.1s warm vs 17s cold).
    "cross-encoder/ms-marco-MiniLM-L-6-v2": ("Xenova/ms-marco-MiniLM-L-6-v2", "onnx/model_fp16.onnx", "tokenizer.json"),
}
_CLEAN_ONNX_CACHE = _HOME / "cache" / "onnx-src"
_COREML_STATIC_PROBE_CHILD_ENV = "WAVEFOUNDRY_COREML_STATIC_PROBE_CHILD"
_coreml_static_probe_cache: dict[tuple[str, ...], bool] = {}

# 1v4mu: the probe's rejection warning carries the child's cause. Bounded,
# because arbitrary ONNX Runtime / CoreML stderr can run to many kilobytes and
# this lands on a warning path; the TAIL is kept because the terminating
# exception line is what identifies the cause.
_PROBE_STDERR_TAIL_CHARS = 600
# Absolute POSIX and Windows paths. Quote characters terminate the match so a
# Python traceback's `File "/abs/path.py", line 3` reduces cleanly. The
# lookbehind requires the path to START a token, so an ordinary prose slash is
# left alone: without it, "GPU/CPU parity failed" scrubs to "GPUCPU parity
# failed", mangling exactly the diagnostic this exists to make readable.
_ABSOLUTE_PATH_RE = re.compile(r"(?<![^\s'\"])(?:[A-Za-z]:[\\/]|/)[^\s'\"]*")


def _probe_failure_detail(returncode: int | None, stderr: str) -> str:
    """Compose the probe's rejection cause: return code plus a bounded tail.

    Child stderr is arbitrary third-party output, so it is SCRUBBED rather than
    composed path-free at the source the way this codebase does for its own
    exceptions (1v0ly). Absolute paths collapse to their basename, which keeps
    the file identity that makes a traceback readable without publishing the
    operator's filesystem layout. ASCII only: this text reaches Windows consoles
    that are not UTF-8.
    """

    def _basename(match: re.Match[str]) -> str:
        token = match.group(0).rstrip("\\/")
        return re.split(r"[\\/]", token)[-1] or "<path>"

    tail = " ".join(_ABSOLUTE_PATH_RE.sub(_basename, stderr or "").split())
    if len(tail) > _PROBE_STDERR_TAIL_CHARS:
        tail = "..." + tail[-_PROBE_STDERR_TAIL_CHARS:]
    detail = f"exit code {returncode}"
    return f"{detail}; stderr tail: {tail}" if tail else detail


def _run_tree_kill(cmd, **kwargs):
    """Run ``cmd`` so a timeout ends its whole process tree (wave 1z8ox).

    The helper is resolved at call time: an upgrade runner may have an older
    ``subprocess_util`` loaded that lacks ``run_with_tree_kill``, so fall back
    to ``isolated_run``.
    """
    run = getattr(subprocess_util, "run_with_tree_kill", None) or subprocess_util.isolated_run
    return run(cmd, **kwargs)


# Wave 1zu53: the framework runs on the system interpreter with the tool venv
# activated in-process (venv_bootstrap, ADR 1p7pb tier 3), so a child started
# from ``sys.executable`` must activate the venv itself before importing any
# third-party package. Without this prelude the probe failed on every system
# Python lacking numpy and setup silently fell back to the CPU. Change 1zyv1: the
# child is an entry, so it sets the bytecode flag and configures the project cache
# before its first framework import (never ``__pycache__`` beside the sources).
_COREML_STATIC_PROBE_PRELUDE = """\
import sys
sys.dont_write_bytecode = True
import bytecode_cache
bytecode_cache.configure()
import venv_bootstrap
venv_bootstrap.activate_tool_venv()
"""

_COREML_STATIC_PROBE_BODY = r"""
import math
import sys
import numpy as np
import accel_embedder as ae

workload, model = sys.argv[1], sys.argv[2]
if workload == "embedder":
    text = "Wavefoundry static CoreML safety and parity probe."
    cached_only = len(sys.argv) > 3 and sys.argv[3] == "--cached-only"
    gpu = ae.StaticShapeEmbedder(model, [ae.COREML_PROVIDER, "CPUExecutionProvider"], cached_only=cached_only)
    first = list(gpu.embed([text] * ae.STATIC_BATCH))
    second = list(gpu.embed([text] * ae.STATIC_BATCH))
    cpu = ae.StaticShapeEmbedder(model, ["CPUExecutionProvider"], cached_only=cached_only)
    cpu_vector = list(cpu.embed([text]))[0]
    if len(first) != ae.STATIC_BATCH or len(second) != ae.STATIC_BATCH:
        raise RuntimeError("static embedder batch shape mismatch")
    if any(np.asarray(vector).shape != (384,) for vector in first + second):
        raise RuntimeError("Arctic S output dimension mismatch")
    cosine = float(np.dot(first[0], cpu_vector) / (
        np.linalg.norm(first[0]) * np.linalg.norm(cpu_vector)
    ))
    if not math.isfinite(cosine) or cosine < 0.95:
        raise RuntimeError("CoreML and CPU embedding parity failed")
    if not gpu.offloads_to_gpu():
        raise RuntimeError("static CoreML graph did not offload")
else:
    passages = ["Wavefoundry reranker safety probe."] * ae.RERANK_STATIC_BATCH
    gpu = ae.StaticShapeReranker(model, [ae.COREML_PROVIDER, "CPUExecutionProvider"])
    first = gpu.rerank("provider safety", passages)
    second = gpu.rerank("provider safety", passages)
    cpu = ae.StaticShapeReranker(model, ["CPUExecutionProvider"])
    cpu_scores = cpu.rerank("provider safety", passages)
    if not (len(first) == len(second) == len(cpu_scores) == ae.RERANK_STATIC_BATCH):
        raise RuntimeError("static reranker batch shape mismatch")
    if not all(math.isfinite(value) for value in first + second + cpu_scores):
        raise RuntimeError("static reranker produced non-finite scores")
    if not gpu.offloads_to_gpu():
        raise RuntimeError("static CoreML reranker did not offload")
"""


def _coreml_static_probe_command(workload: str, model_name: str) -> list[str]:
    """The isolated probe child: activate the tool venv, then run the probe body.

    Runs with the scripts directory as its working directory, so ``-c`` finds
    ``venv_bootstrap`` and ``accel_embedder`` there.
    """
    return [
        subprocess_util.windowless_pythonw() or sys.executable,
        "-c", _COREML_STATIC_PROBE_PRELUDE + _COREML_STATIC_PROBE_BODY,
        workload, model_name,
    ]


def _coreml_static_probe_passes(model_name: str, workload: str, *, cached_only: bool = False) -> bool:
    """Crash-isolate the production static CoreML graph before in-process use.

    Python exception handling cannot catch an ONNX Runtime/CoreML SIGSEGV. The
    child executes the exact static embedder or reranker graph, repeats a full
    batch, and checks CPU parity/shape. An abnormal exit or timeout therefore
    downgrades the parent safely instead of terminating the MCP/index process.
    """
    if os.environ.get(_COREML_STATIC_PROBE_CHILD_ENV) == "1":
        return True
    key = (workload, model_name)
    if key in _coreml_static_probe_cache:
        return _coreml_static_probe_cache[key]
    if cached_only:
        # A missing offline reference model must not disqualify a later setup
        # probe that can populate its cache.
        key = (workload, model_name, "cached-only")
        if key in _coreml_static_probe_cache:
            return _coreml_static_probe_cache[key]
    if workload not in {"embedder", "reranker"}:
        return False
    child_env = os.environ.copy()
    child_env[_COREML_STATIC_PROBE_CHILD_ENV] = "1"
    try:
        command = _coreml_static_probe_command(workload, model_name)
        if cached_only:
            command.append("--cached-only")
        completed = _run_tree_kill(
            command,
            cwd=str(Path(__file__).resolve().parent),
            env=child_env,
            capture_output=True,
            text=True,
            timeout=300,
            check=False,
        )
        passed = completed.returncode == 0
        detail = (
            ""
            if passed
            else _probe_failure_detail(completed.returncode, completed.stderr or "")
        )
    except Exception as exc:
        passed = False
        # The exception's own str embeds the command, and the command embeds the
        # whole probe source. Name the class only; TimeoutExpired vs OSError is
        # the distinction that matters here.
        detail = f"probe did not complete: {type(exc).__name__}"
    _coreml_static_probe_cache[key] = passed
    if not passed:
        print(
            f"[wavefoundry][GPU] WARNING: isolated CoreML {workload} probe failed; "
            "using the safe CPU/fallback path for this process."
            + (f" Cause: {detail}" if detail else ""),
            file=sys.stderr,
            flush=True,
        )
    return passed


def _fastembed_cache_dir() -> Path:
    return Path(os.getenv("FASTEMBED_CACHE_PATH") or str(_HOME / "cache" / "fastembed"))


def _model_repo_dir(model_name: str) -> Optional[Path]:
    base = _fastembed_cache_dir()
    for nm in (model_name, *_MODEL_CACHE_DIR_ALIASES.get(model_name, ())):
        d = base / f"models--{nm.replace('/', '--')}"
        if d.is_dir():
            return d
    return None


def _hf_download_cached_first(repo: str, filename: str, cache_dir: str) -> str:
    """Resolve a Hub file from the local cache first, downloading only if it isn't cached.

    Wave 1p5cx: a plain ``hf_hub_download`` makes an online metadata round-trip (revision/etag
    check) on EVERY call even when the file is cached — which emits the per-process
    ``unauthenticated requests to the HF Hub`` warning and adds latency to every reindex (the
    launcher prewarms these models on each spawn). ``local_files_only=True`` returns the cached
    path with no network; only if the file isn't cached do we fall back to an online download
    (then it's cached for next time). This is the standard HF idiom — no global offline state."""
    from huggingface_hub import hf_hub_download
    try:
        return hf_hub_download(repo, filename, cache_dir=cache_dir, local_files_only=True)
    except Exception:
        pass
    # Wave 1vglb (1vgla): a cache miss must never DRIFT the cache. The pre-1vglb fallback
    # downloaded ``main`` unpinned, so one defective ``refs/main`` (model set 2 shipped a
    # trailing newline) turned into an unpinned ~100 MB re-download that repointed the
    # cache at a newer Hub head and made the model asset unrebuildable. Pin the online
    # branch to the canonical model-set revision for managed repos and say so on stderr,
    # so a persisting miss is operator-visible instead of a silent per-process download.
    # This helper serves only the clean-ONNX cache (every caller passes _CLEAN_ONNX_CACHE),
    # so the pin resolves by (upstream, target="onnx-src"): the arctic upstream is shared
    # by the fastembed component at a DIFFERENT revision (delivery finding F-1vglb-01).
    revision = _canonical_revision_for(repo, _CLEAN_ONNX_TARGET)
    print(
        f"[wavefoundry] {repo!r}/{filename!r} not in the local cache; fetching "
        + (f"pinned revision {revision[:12]}." if revision
           else "the default revision (no model-set pin: unmanaged repo, or the canonical manifest is unavailable)."),
        file=sys.stderr, flush=True,
    )
    download_kwargs = {"cache_dir": cache_dir}
    if revision:
        download_kwargs["revision"] = revision
    # Wave 1p939: this is a non-setup launcher (MCP index_build, dashboard watcher, background
    # refresh) — apply the same CA ladder wf setup uses before the online attempt, once per process,
    # then fall back through the same reactive candidate ladder _warm_model uses on a cert-verify
    # failure (delivery-phase council finding: the proactive step alone isn't full ladder parity).
    import setup_index
    path = setup_index.download_with_deadline(
        lambda: hf_hub_download(repo, filename, **download_kwargs), repo, cache_dir,
    )
    if revision:
        # huggingface_hub writes refs/<revision> only when the revision is symbolic; a
        # commit-hash pin leaves no refs/main, so the next process would miss ``main``
        # again and the cache could never attest (delivery finding F-1vglb-02). Write the
        # normalized ref once, never repointing one that already exists.
        _ensure_ref_main(Path(cache_dir), repo, revision)
    return path


_CLEAN_ONNX_TARGET = "onnx-src"


def _canonical_revision_for(repo: str, target: str) -> str | None:
    """The model-set-pinned Hub revision for a managed repo in one target cache, or None.

    Resolved from the canonical verification manifest by (``upstream``, ``target``): the
    same upstream may be pinned at different revisions per target cache, so an upstream-only
    match would pin the wrong component. Unmanaged repos (or targets) return None.
    """
    try:
        import model_bundle
        manifest = model_bundle.load_canonical_verification_manifest()
    except Exception:
        return None
    for component in manifest.get("components", []):
        if component.get("upstream") == repo and component.get("target") == target:
            revision = str(component.get("revision") or "").strip()
            return revision or None
    return None


def _ensure_ref_main(cache_dir: Path, repo: str, revision: str) -> None:
    """Best-effort: create ``models--<org>--<name>/refs/main`` (40-byte form) if absent."""
    ref = cache_dir / f"models--{repo.replace('/', '--')}" / "refs" / "main"
    pinned = revision.strip().encode("utf-8")
    try:
        if ref.exists():
            raw = ref.read_bytes()
            # F-1vglb-03: a legacy ref that already names the pin but carries the newline is
            # normalized in place; a ref that points elsewhere is never repointed.
            if raw != pinned and raw.strip() == pinned:
                ref.write_bytes(pinned)
            return
        ref.parent.mkdir(parents=True, exist_ok=True)
        ref.write_bytes(pinned)
    except OSError:
        pass


def _resolve_clean_onnx(model_name: str) -> Optional[tuple[str, str]]:
    """For a CoreML-hostile model, return (clean_onnx_path, tokenizer_path) from a clean export,
    downloading + caching it under ``~/.wavefoundry/cache/onnx-src`` (cached-first; no network when
    already present). None when the model has no clean source, or it isn't cached and the machine is
    offline.
    """
    src = CLEAN_ONNX_SOURCES.get(model_name)
    if src is None:
        return None
    repo, onnx_file, tok_file = src
    try:
        onnx_path = _hf_download_cached_first(repo, onnx_file, str(_CLEAN_ONNX_CACHE))
        tok_path = _hf_download_cached_first(repo, tok_file, str(_CLEAN_ONNX_CACHE))
    except ModelDownloadDeadline:
        raise
    except Exception as exc:
        # Wave 1p939 (delivery-phase fix): log before degrading so a persisting CA-trust failure
        # is operator-visible instead of silently looking like a GPU/accel failure (the diagnostic
        # _hf_download_cached_first raises would otherwise be discarded here with no trace).
        print(f"[wavefoundry] clean ONNX fetch for {model_name!r} failed ({exc}); falling back to "
              "the resident model path.", file=sys.stderr, flush=True)
        return None
    return os.path.realpath(onnx_path), tok_path


def _ensure_fastembed_model_cached(model_name: str) -> None:
    """Cold-cache safety: download the model's fastembed-resident ONNX if it isn't cached yet.

    Without this, a model whose resident graph we use directly (any model with no
    ``CLEAN_ONNX_SOURCES`` entry, so no self-downloading ``hf_hub_download`` path) silently
    fails the static-shape build whenever a launcher spawns the indexer WITHOUT first running
    ``setup_index.prewarm_models`` — most notably the dashboard's file-watcher, which spawns
    ``indexer.py --content all`` directly. The accel build then returns ``None`` and the whole
    docs layer falls back to fastembed on CPU. Fetching the resident model here (idempotent;
    a no-op once cached, honors HF offline) makes the GPU path robust for every launcher, not
    just the ones that prewarm. Uses fastembed itself so the weights are byte-identical to the
    CPU fallback path (no risk of a different export changing the vectors)."""
    try:
        from fastembed import TextEmbedding
        venv_bootstrap.disable_onnxruntime_telemetry()
        cache_dir = str(_fastembed_cache_dir())
        # Wave 1p5cx: cached-first so an already-warm model makes no Hub round-trip (no
        # unauthenticated-request warning); download only on a genuine cache miss.
        try:
            TextEmbedding(model_name=model_name, cache_dir=cache_dir, local_files_only=True)
        except ModelDownloadDeadline:
            raise
        except Exception:
            # Wave 1p939: apply the same CA ladder wf setup uses before the online attempt, then
            # fall back through the reactive candidate ladder on a persisting cert-verify failure
            # (delivery-phase fix: this was the one named call site still missing ladder parity).
            import setup_index
            try:
                setup_index.download_with_deadline(
                    lambda: TextEmbedding(model_name=model_name, cache_dir=cache_dir), model_name, cache_dir,
                )
            except ModelDownloadDeadline:
                raise
            except Exception as exc:
                # Log before this function's own best-effort swallow degrades to the CPU path —
                # see _resolve_clean_onnx.
                print(f"[wavefoundry] resident model fetch for {model_name!r} failed ({exc}); "
                      "falling back to the CPU embedder path.", file=sys.stderr, flush=True)
                raise
    except ModelDownloadDeadline:
        raise
    except Exception:
        pass


def _resolve_model_files(model_name: str) -> Optional[tuple[str, str]]:
    """Return (onnx_path, tokenizer_json_path) for the embedder.

    Prefers a CoreML-friendly clean export (``CLEAN_ONNX_SOURCES``) when one is registered;
    otherwise uses the model's fastembed-resident ONNX, downloading it on a cold cache so the GPU
    path doesn't degrade to CPU when prewarm was skipped.

    The resident-graph branch below is LIVE on two routes, even with every shipped model
    registered in ``CLEAN_ONNX_SOURCES``: models with no registry entry, and registered models
    whose clean-export fetch FAILS (``_resolve_clean_onnx`` degrades to ``None`` on an offline
    cold cache or CA-trust failure and logs "falling back to the resident model path"). The
    offline-fallback tests execute this branch for registered models; do not mislabel it dead
    (wave 1ve3e corrected exactly that claim after it propagated into a removal
    recommendation). The fastembed cache is independently load-bearing too:
    ``indexer._get_embedder`` reaches fastembed by its own path for small incremental runs and
    when accel is unavailable on a GPU host.
    """
    clean = _resolve_clean_onnx(model_name)
    if clean is not None:
        return clean
    def resident_files():
        repo = _model_repo_dir(model_name)
        if repo is None:
            return None
        weights = [p for p in repo.glob("snapshots/**/*.onnx") if p.is_file()]
        tokenizers = [p for p in repo.glob("snapshots/*/tokenizer.json") if p.is_file()]
        if weights and tokenizers:
            return os.path.realpath(weights[0]), str(tokenizers[0])
        return None
    files = resident_files()
    if files is None:
        _ensure_fastembed_model_cached(model_name)
        files = resident_files()
    return files


# Wave 1p935 (CPU-INT8 embedder): mirrors RERANKER_CPU_ONNX_FILE below — a gold-labeled NL→code
# eval showed INT8 = FP16 recall (0/30 regressions, ADR 1p92d), so a CPU-bound machine embeds at
# INT8 instead of the fastembed-resident full-precision model.
EMBEDDER_CPU_ONNX_FILE = "onnx/model_int8.onnx"


def _resolve_embedder_cpu_files(model_name: str) -> Optional[tuple[str, str]]:
    """Return (int8_onnx_path, tokenizer_path) for the CPU embedder path, from the same clean repo
    as the GPU FP16 export (``CLEAN_ONNX_SOURCES``). Downloads + caches under ``onnx-src``
    (HF-offline-safe). None when the model has no clean source or the INT8 export isn't reachable —
    the caller then falls back to the fastembed-resident full-precision model."""
    src = CLEAN_ONNX_SOURCES.get(model_name)
    if src is None:
        return None
    repo, _fp16_file, tok_file = src
    try:
        onnx_path = _hf_download_cached_first(repo, EMBEDDER_CPU_ONNX_FILE, str(_CLEAN_ONNX_CACHE))
        tok_path = _hf_download_cached_first(repo, tok_file, str(_CLEAN_ONNX_CACHE))
    except ModelDownloadDeadline:
        raise
    except Exception as exc:
        print(f"[wavefoundry] embedder CPU ONNX fetch for {model_name!r} failed ({exc}); falling "
              "back to the fastembed-resident model.", file=sys.stderr, flush=True)
        return None
    return os.path.realpath(onnx_path), tok_path


# Wave 1p52p (CPU fallback): a small cross-encoder reranker also runs usefully on the CPU EP — but
# the FP16 export fails to init at ORT_ENABLE_ALL (a SimplifiedLayerNormFusion cast bug) and is slow,
# while the INT8 export runs at full optimization. Use the same repo's INT8 export,
# one query/passage per call so unrelated passages cannot affect its quantized activation range.
RERANKER_CPU_ONNX_FILE = "onnx/model_int8.onnx"


def _resolve_reranker_cpu_files(model_name: str) -> Optional[tuple[str, str]]:
    """Return (int8_onnx_path, tokenizer_path) for the CPU reranker fallback, from the same clean repo
    as the GPU FP16 export. Downloads + caches under ``onnx-src`` (HF-offline-safe). None when the
    model has no clean source or the INT8 export isn't reachable."""
    src = CLEAN_ONNX_SOURCES.get(model_name)
    if src is None:
        return None
    repo, _fp16_file, tok_file = src
    try:
        onnx_path = _hf_download_cached_first(repo, RERANKER_CPU_ONNX_FILE, str(_CLEAN_ONNX_CACHE))
        tok_path = _hf_download_cached_first(repo, tok_file, str(_CLEAN_ONNX_CACHE))
    except Exception as exc:
        # Wave 1p939 (delivery-phase fix): log before degrading — see _resolve_clean_onnx.
        print(f"[wavefoundry] reranker CPU ONNX fetch for {model_name!r} failed ({exc}); falling "
              "back to the resident model path.", file=sys.stderr, flush=True)
        return None
    return os.path.realpath(onnx_path), tok_path


def _safe(model_name: str) -> str:
    return model_name.replace("/", "__")


# Wave 1zf1w: ONNX Runtime names a CoreML cache entry from a hash of the ONNX
# path only, so an ONNX Runtime upgrade that partitioned the graph differently
# loaded the old compile (the reranker's stale partition 0 had no ``logits``
# output). The directory is therefore keyed by the ONNX Runtime version and a
# digest of the provider options and the static graph. A failed probe must
# leave other runtimes' and other revisions' compiles intact.
_COREML_FORMAT = "MLProgram"
_COREML_UNITS = "ALL"


def _cache_directory(path: Path, *, create: bool = True) -> None:
    """Check each component before creating anything beneath it, including on a hit."""
    for directory in (*reversed(path.parents), path):
        try:
            info = directory.lstat()
        except FileNotFoundError:
            if not create:
                raise
            directory.mkdir(mode=0o700, exist_ok=True)
            info = directory.lstat()
        # macOS spells temporary homes under both /var and /private/var.
        # Trust only the root-owned system aliases, never a link below them.
        if (sys.platform == "darwin" and directory in (Path("/tmp"), Path("/var"))
                and info.st_uid == 0 and stat.S_ISLNK(info.st_mode)
                and directory.resolve(strict=True) == Path("/private") / directory.name):
            continue
        if not stat.S_ISDIR(info.st_mode) or directory.name == "..":
            raise OSError("Unsafe CoreML cache path")
    if os.name == "posix" and (info.st_uid != os.geteuid() or info.st_mode & 0o077):
        raise PermissionError("CoreML cache entry is not private")


def _check_cache_contents(directory: Path) -> bool:
    """Reject redirects anywhere ORT can write and report whether the directory has files."""
    # ORT opens its own partition files beneath ModelCacheDirectory.
    populated = False
    with os.scandir(directory) as entries:
        for entry in entries:
            info = entry.stat(follow_symlinks=False)
            if stat.S_ISDIR(info.st_mode):
                populated |= _check_cache_contents(Path(entry.path))
            elif not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise OSError("Unsafe CoreML cache entry")
            else:
                populated = True
    return populated


def _graph_digest(path: Path, *identity: str) -> str:
    hasher = hashlib.sha256()
    for value in identity:
        hasher.update(value.encode() + b"\0")
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def _static_graph_digest(path: Path, source_identity: str | None = None) -> str:
    return _graph_digest(path, _COREML_FORMAT, _COREML_UNITS, source_identity or path.parent.name, path.name)


def _coreml_model_dir(root: Path, model_name: str) -> Path:
    name = _safe(model_name)
    if name in {"", ".", ".."} or Path(name).name != name:
        raise ValueError("Invalid CoreML model cache name")
    return root / name


def _coreml_cache_dir(model_name: str, static_path: Path, ort_version: str,
                      *, source_identity: str | None = None) -> Path:
    """The CoreML ``ModelCacheDirectory`` for ``static_path`` under this ONNX Runtime."""
    variant = _coreml_model_dir(_COREML_CACHE, model_name) / f"{_COREML_FORMAT}_{_COREML_UNITS}"
    if not re.fullmatch(r"[A-Za-z0-9._+-]+", ort_version):
        raise ValueError("Invalid ONNX Runtime version")
    key = variant / f"ort-{ort_version}-{_static_graph_digest(static_path, source_identity)}"
    _cache_directory(key)
    if not _check_cache_contents(key):
        # Test the cold write without requiring a write for a cache hit.
        with tempfile.TemporaryFile(dir=key):
            pass
    return key


def _static_graph_exists(path: Path) -> bool:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise OSError("Unsafe static ONNX cache entry")
    return True


def _gpu_static_graph(model_name: str, source: str, tokenizer: str, gpu: str,
                      *, batch: int, output_is_logit: bool = False) -> tuple[Path, str | None]:
    prefix = "rerank_static" if output_is_logit else "static"
    filename = f"{prefix}_{batch}x{STATIC_SEQ}.onnx"
    if gpu != COREML_PROVIDER:
        path = _ONNX_CACHE / _safe(model_name) / filename
        if not path.exists():
            build_static_onnx(source, str(path), batch=batch, output_is_logit=output_is_logit)
        return path, None

    # The Hub may resolve the weights to a blob shared across revisions. The
    # tokenizer still names the snapshot. Never reuse a name-only derivative.
    clean = CLEAN_ONNX_SOURCES.get(model_name)
    revision = _canonical_revision_for(clean[0], _CLEAN_ONNX_TARGET) if clean else None
    identity = _graph_digest(Path(source), model_name, revision or "", Path(tokenizer).parent.name)
    directory = _coreml_model_dir(_ONNX_CACHE, model_name) / identity
    path = directory / filename
    try:
        _cache_directory(directory, create=False)
    except FileNotFoundError:
        pass
    else:
        if _static_graph_exists(path):
            return path, identity

    # A read-only legacy reranker can supply the ONNX bytes, never the
    # compilation identity. Keep the same revision key for either layout.
    legacy = directory.parent / filename
    if output_is_logit and _static_graph_exists(legacy):
        pinned = _pinned_onnx(source, batch, STATIC_SEQ, output_is_logit=True)
        if _graph_digest(legacy) == hashlib.sha256(pinned.SerializeToString()).hexdigest():
            return legacy, identity
    _cache_directory(directory)
    build_static_onnx(source, str(path), batch=batch, output_is_logit=output_is_logit)
    return path, identity


def _pinned_onnx(src_onnx: str, batch: int, seq: int, output_is_logit: bool):
    """Pin the model's symbolic batch/seq input+output dims to a fixed (batch, seq).

    Sets the dims directly on the protobuf rather than via
    ``onnx.tools.update_model_dims.update_inputs_outputs_dims`` — the latter runs a strict
    ``check_model`` that rejects some fastembed-optimized graphs whose
    ``LayerNormalization`` declared at opset 11). ORT re-infers the internal shapes from the
    fixed inputs. Requires ``onnx``.

    ``output_is_logit`` (1p52p, cross-encoder reranker): the output is a relevance logit
    ``[batch, 1]``, so pin only dim0=batch — pinning dim1 would clobber the singleton score dim.
    The bi-encoder embedder output is ``[batch, seq, hidden]`` and pins dim0+dim1 (the default).
    """
    import onnx

    def _pin(value_infos, *, pin_second: bool) -> None:
        for vi in value_infos:
            dims = vi.type.tensor_type.shape.dim
            if len(dims) >= 1:
                dims[0].dim_value = batch
                dims[0].ClearField("dim_param")
            if pin_second and len(dims) >= 2:
                dims[1].dim_value = seq
                dims[1].ClearField("dim_param")
            # any 3rd dim (hidden size) is left untouched

    model = onnx.load(src_onnx)
    _pin(model.graph.input, pin_second=True)             # input_ids / attention_mask / token_type_ids → [batch, seq]
    _pin([model.graph.output[0]], pin_second=not output_is_logit)  # [batch,seq,hidden] | logit [batch,1]
    return model


def build_static_onnx(
    src_onnx: str,
    out_path: str,
    batch: int = STATIC_BATCH,
    seq: int = STATIC_SEQ,
    output_is_logit: bool = False,
) -> str:
    import onnx

    model = _pinned_onnx(src_onnx, batch, seq, output_is_logit)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    # Atomic publish: a concurrent reader (another indexer subprocess, or the server lazily building the
    # reranker while setup_index prewarms the same model) must never mmap a half-written graph → ORT
    # abort/segfault. Write to a private temp path, then os.replace (atomic on the same filesystem).
    # Last writer wins and both builds are byte-identical, so the race is benign once torn reads can't happen.
    with tempfile.TemporaryDirectory(dir=os.path.dirname(out_path)) as scratch:
        tmp_path = os.path.join(scratch, "static.onnx")
        onnx.save(model, tmp_path)
        os.replace(tmp_path, out_path)
    return out_path


def _cached_embedder_files(model_name: str, gpu: bool) -> Optional[tuple[str, str]]:
    """Read the clean model and tokenizer from the local Hub cache without downloading."""
    from huggingface_hub import try_to_load_from_cache
    repo, fp16_file, tokenizer = CLEAN_ONNX_SOURCES[model_name]
    files = [try_to_load_from_cache(repo, name, cache_dir=str(_CLEAN_ONNX_CACHE))
             for name in (fp16_file if gpu else EMBEDDER_CPU_ONNX_FILE, tokenizer)]
    if all(isinstance(path, str) and Path(path).is_file() for path in files):
        return os.path.realpath(files[0]), files[1]
    return None


def cached_evaluation_gpu(model_name: str):
    """Qualify the explicitly selected or available GPU for an offline evaluation."""
    import provider_policy
    available = _available_gpu_providers()
    request = os.environ.get(REQUESTED_PROVIDER_ENV, "auto").strip().lower()
    selected = (provider_policy.PROVIDER_REQUESTS.get(request) if request not in ("", "auto")
                else os.environ.get(SETUP_SELECTED_ENV))
    if selected or request not in ("", "auto"):
        available = [provider for provider in available if provider == selected]
    if not available:
        return None
    return make_embedder(model_name, available, cached_only=True)


class StaticShapeEmbedder:
    """fastembed-compatible embedder backed by a static-shape ONNX. Dual precision by provider
    (wave 1p935, mirrors ``StaticShapeReranker``):

    - **GPU** (CoreML/CUDA/ROCm/DirectML): the **FP16** clean export (``CLEAN_ONNX_SOURCES``,
      ``_resolve_model_files``).
    - **CPU** (no GPU available): the **INT8** export (``_resolve_embedder_cpu_files``) on
      ``CPUExecutionProvider`` — a gold-labeled NL→code eval showed INT8 = FP16 recall on the
      reranked retrieval path (0/30 regressions, ADR `1p92d`).

    A GPU provider in ``providers`` selects the FP16/GPU path; otherwise the INT8/CPU path. Callers
    use ``make_embedder`` rather than constructing directly.

    ``embed(texts)`` yields one L2-normalized CLS vector per text (matching fastembed's
    ``TextEmbedding.embed``), batching internally to the fixed ``STATIC_BATCH``.
    """

    def __init__(self, model_name: str, providers: Iterable[str], *, cached_only: bool = False) -> None:
        import numpy as np  # noqa: F401  (import-time availability check)
        import onnxruntime as ort
        venv_bootstrap.disable_onnxruntime_telemetry(ort)
        from tokenizers import Tokenizer

        gpu = next((p for p in providers if p in GPU_PROVIDERS), None)
        files = None
        if cached_only:
            files = _cached_embedder_files(model_name, gpu is not None)
            if files is None:
                raise FileNotFoundError(f"No cached ONNX/tokenizer for {model_name!r}")
        if gpu == COREML_PROVIDER and not _coreml_static_probe_passes(
            model_name, "embedder", cached_only=cached_only
        ):
            # Consult the crash-isolated child before resolving/building the graph or creating
            # any CoreML objects in this long-lived process.  In particular, a cached rejection
            # must never reconstruct the parent session: CoreML can fail natively during session
            # construction as well as prediction, beyond Python exception handling.
            raise RuntimeError("isolated CoreML static embedder probe failed")
        so = ort.SessionOptions()
        so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL

        if gpu is not None:
            # GPU FP16 path.
            files = files or _resolve_model_files(model_name)
            if files is None:
                raise FileNotFoundError(f"No cached ONNX/tokenizer for {model_name!r}")
            src_onnx, tok_path = files
            static_path, identity = _gpu_static_graph(model_name, src_onnx, tok_path, gpu, batch=STATIC_BATCH)
            provs: list = []
            if gpu == COREML_PROVIDER:
                # ORT does no staleness check of its own; the key carries the ORT version and
                # a digest of the options and graph (see _coreml_cache_dir).
                coreml_cache = _coreml_cache_dir(model_name, static_path, ort.__version__, source_identity=identity)
                provs.append((COREML_PROVIDER, {
                    "ModelFormat": _COREML_FORMAT,
                    "MLComputeUnits": _COREML_UNITS,
                    "ModelCacheDirectory": str(coreml_cache),
                }))
            else:  # CUDA / ROCm / DirectML — static shapes help; no compiled-model cache option
                provs.append(gpu)
            provs.append("CPUExecutionProvider")
            self.provider = gpu
        else:
            # CPU INT8 path (wave 1p935), running the DYNAMIC clean export rather than a
            # batch-pinned graph (wave 1v454).
            #
            # The INT8 export quantizes activations with DynamicQuantizeLinear, whose scale is a
            # per-tensor scalar derived from ReduceMin/ReduceMax over the whole input tensor --
            # batch dimension included. A row's quantized values therefore depend on its batch
            # neighbours, so pinning the batch to STATIC_BATCH and padding with empty rows made a
            # chunk's stored vector a function of whichever chunks shared its batch. ``embed``
            # now submits exactly one real row per call on this path, which requires a graph whose
            # batch dimension is free, so we load the shipped dynamic export directly instead of
            # building a pinned derivative. That also drops a locally generated artifact that was
            # never hash-verified in favour of one the model-set manifest covers.
            files = files or _resolve_embedder_cpu_files(model_name)
            if files is None:
                raise FileNotFoundError(f"No cached INT8 ONNX/tokenizer for embedder {model_name!r}")
            src_onnx, tok_path = files
            static_path = Path(src_onnx)
            provs = ["CPUExecutionProvider"]
            self.provider = "CPUExecutionProvider"

        self.model_name = model_name
        self.session = ort.InferenceSession(str(static_path), sess_options=so, providers=provs)
        self.input_names = [i.name for i in self.session.get_inputs()]
        self.tokenizer = Tokenizer.from_file(tok_path)
        self.tokenizer.enable_truncation(max_length=STATIC_SEQ)
        self.tokenizer.enable_padding(length=STATIC_SEQ)

    def embed(self, texts: Iterable[str], batch_size: Optional[int] = None, **_: object) -> Iterator["np.ndarray"]:  # type: ignore[name-defined]
        import numpy as np

        items = [t if isinstance(t, str) else str(t) for t in texts]
        # Wave 1v454: on the INT8/CPU path a row's quantized values depend on its batch
        # neighbours (see __init__), so encode exactly one real row per call and never pad the
        # batch dimension. That makes each vector a function of its own text, which is what lets
        # a query match the index it searches and makes re-indexing reproducible. Measured on
        # 512-token chunks, single-row CPU throughput is 0.96x of batched -- the pinned batch was
        # not buying speed here, because the graph pads every row to STATIC_SEQ regardless.
        #
        # The GPU FP16 graph carries no quantization ops and was measured composition-invariant
        # (cos 1.0), and the GPU genuinely amortizes its fixed dispatch cost over a full batch, so
        # that path keeps STATIC_BATCH unchanged.
        single_row = self.provider == "CPUExecutionProvider"
        stride = 1 if single_row else STATIC_BATCH
        for start in range(0, len(items), stride):
            chunk = items[start:start + stride]
            real = len(chunk)
            # Pad the batch dim to the fixed STATIC_BATCH (empty strings; sliced off below).
            # Never on the single-row path: a padding row would change the activation range.
            if single_row:
                padded = chunk
            else:
                padded = chunk + [""] * (STATIC_BATCH - real) if real < STATIC_BATCH else chunk
            enc = self.tokenizer.encode_batch(padded)
            feats = {
                "input_ids": np.array([e.ids for e in enc], dtype=np.int64),
                "attention_mask": np.array([e.attention_mask for e in enc], dtype=np.int64),
                "token_type_ids": np.array([e.type_ids for e in enc], dtype=np.int64),
            }
            feed = {n: feats[n] for n in self.input_names}
            hidden = self.session.run(None, feed)[0]            # [STATIC_BATCH, STATIC_SEQ, H]
            cls = hidden[:, 0, :].astype(np.float32)            # CLS pooling (matches fastembed)
            cls /= np.clip(np.linalg.norm(cls, axis=1, keepdims=True), 1e-9, None)
            for r in range(real):
                yield cls[r]

    def offloads_to_gpu(self, threshold: float = 1.5) -> bool:
        """Return True if a full batch actually runs on the GPU (not CPU fallback).

        Not every model's graph is GPU-friendly: a fastembed-*optimized* graph with fused
        operators can shatter into many CoreML/CPU partitions and run CPU-bound,
        which is no faster than fastembed. We measure the CPU-time/wall-time ratio of a warm batch —
        a GPU-offloaded run leaves the CPU near-idle (ratio « 1); a CPU-bound run pegs cores (ratio » 1).
        The first call also pays the one-time CoreML compile (warmup).
        """
        import time

        probe = ["warmup probe sentence for hardware offload measurement"] * STATIC_BATCH
        list(self.embed(probe))  # warmup / compile
        wall0, cpu0 = time.time(), time.process_time()
        for _ in range(2):
            list(self.embed(probe))
        wall, cpu = time.time() - wall0, time.process_time() - cpu0
        return wall > 0 and (cpu / wall) < threshold


def _available_gpu_providers() -> list[str]:
    """GPU providers actually available in this onnxruntime, honoring an explicit CPU request.

    The accel path is gated by AVAILABILITY (not the fastembed-based 1p4u5 provider probe): that
    probe loads the model with ``local_files_only`` and transiently fails on a fresh/cleared model
    cache (model not downloaded yet) → CPU fallback. The static-shape path doesn't use fastembed and
    has its own ``offloads_to_gpu`` gate, so it must not be disabled by that probe.
    """
    requested = os.environ.get(REQUESTED_PROVIDER_ENV, "auto").strip().lower()
    if requested == "cpu":
        return []
    # setup_index records the probed provider decision before spawning prewarm/indexer subprocesses.
    # Honor a CPU decision here; otherwise a later raw-availability check can re-enable CoreML after
    # the bounded setup probe rejected it, which can crash in ONNX/CoreML native code before Python can
    # catch the failure. An explicit operator GPU request still takes precedence via provider_policy.
    setup_selected = os.environ.get(SETUP_SELECTED_ENV, "").strip()
    if setup_selected == "CPUExecutionProvider" and requested in ("", "auto"):
        return []
    try:
        import onnxruntime as ort
        venv_bootstrap.disable_onnxruntime_telemetry(ort)
        available = set(ort.get_available_providers())
    except Exception:
        return []
    return [p for p in GPU_PROVIDERS if p in available]


# Wave 1p5py (revised 1p5qp per field report 091yp/091yn): CUDA 12-vs-13 ABI gap.
# On Arch/CachyOS-style hosts onnxruntime-gpu is built for the CUDA 12 ABI but the
# system has only CUDA 13, so the CUDA provider can't load and the GPU sits idle.
# We do NOT attempt a symlink shim — CUDA 13's cuBLAS exports different ELF version
# symbols (VERNEED) than CUDA 12, so a .so.13→.so.12 symlink is rejected by the
# loader (091yp). Instead we detect the gap on the FILESYSTEM (not via the linker
# path) and surface a loud, accurate one-time warning so the install/upgrade agent
# never sees a silent CPU fallback — even when ORT doesn't list CUDA at all (091yn).
_cuda12_gap_warned = False


def _warn_cuda12_gap_once(remediation: str) -> None:
    global _cuda12_gap_warned
    if _cuda12_gap_warned:
        return
    _cuda12_gap_warned = True
    print(f"[wavefoundry][GPU] WARNING: {remediation}", file=sys.stderr, flush=True)


def _warn_cuda12_gap_if_present() -> None:
    """Filesystem-probe for the CUDA 12-ABI gap and surface a one-time warning. Never raises.

    Detection is filesystem-based (`provider_policy.detect_cuda12_abi_gap`), so it fires even
    when the CUDA libs aren't on the linker path and ORT doesn't list CUDAExecutionProvider at
    all (091yn — the silent-on-fresh-Arch case). No shim is attempted (091yp).
    """
    try:
        import provider_policy as pp
        gap = pp.detect_cuda12_abi_gap()
    except Exception:
        return
    if gap is not None:
        _warn_cuda12_gap_once(gap.remediation)


def make_embedder(model_name: str, providers: Iterable[str], *, cached_only: bool = False):
    """Return a ``StaticShapeEmbedder``: FP16 on a GPU that actually offloads this model's graph,
    else INT8 on the CPU EP when an INT8 clean-export source exists (wave 1p935); otherwise
    ``None`` so the caller falls back to fastembed.

    The GPU provider is taken from ``providers`` (the 1p4u5 selection) if present, else from what's
    actually AVAILABLE — so a transient fastembed-probe failure (e.g. fresh cache) doesn't disable
    acceleration. Never raises — any failure (no GPU, missing ``onnx``/model, fragmented graph)
    degrades to the CPU INT8 path, then to ``None`` (fastembed). When an NVIDIA GPU is present but
    CUDA can't load (the CUDA 12-vs-13 ABI gap), surfaces a loud warning instead of a silent CPU
    fallback (wave 1p5py/1p5qp) — including when CUDA isn't selected at all (091yn).
    """
    provider_list = list(providers)
    gpu = [p for p in provider_list if p in GPU_PROVIDERS]
    if not gpu:
        gpu = _available_gpu_providers()
        if not gpu:
            # 091yn: on a fresh CUDA-13 host ORT may not even list CUDA, so we'd never
            # reach the CUDA-selected path below — probe + warn proactively here.
            _warn_cuda12_gap_if_present()
    try:
        import onnx  # noqa: F401  (static-shape pin dependency — needed for both the GPU FP16 and
        import onnxruntime  # noqa: F401  # CPU INT8 static-graph builds)
        venv_bootstrap.disable_onnxruntime_telemetry(onnxruntime)
        import tokenizers  # noqa: F401
    except ImportError:
        return None
    if gpu:
        # This machine has a GPU → it runs the FULL-precision (FP16) pipeline per ADR 1p92d.
        # If this specific model's graph doesn't actually offload (a fragmented CoreML graph),
        # fall back to fastembed FULL precision — NOT the INT8-CPU path. INT8 is the classification
        # for a CPU-BOUND machine (no GPU at all); using it here for one model while another model
        # runs FP16 on the same GPU machine would split the pipeline's precision (violates 1p937)
        # AND diverge from _predicted_precision_class (which reports "full" whenever a GPU exists),
        # which would then force perpetual re-embeds via the 1p936 precision-in-version guard.
        try:
            embedder = StaticShapeEmbedder(model_name, gpu + ["CPUExecutionProvider"],
                                          cached_only=cached_only)
            if embedder.offloads_to_gpu():
                return embedder
            if CUDA_PROVIDER in gpu:
                _warn_cuda12_gap_if_present()  # CUDA selected but didn't offload — surface the gap
        except ModelDownloadDeadline:
            raise
        except Exception:
            if CUDA_PROVIDER in gpu:
                _warn_cuda12_gap_if_present()
        return None  # GPU present but no offload → fastembed FULL (caller's fallback), not INT8
    # Wave 1p935: NO GPU on this machine (CPU-bound) → try the INT8-CPU path before giving up to
    # fastembed. _resolve_embedder_cpu_files returns None (→ FileNotFoundError → caught below) when
    # this model has no INT8 clean-export source, so this is a no-op (→ fastembed full) for
    # unregistered models. Matches _predicted_precision_class: no-GPU + in CLEAN_ONNX_SOURCES → int8.
    try:
        return StaticShapeEmbedder(model_name, ["CPUExecutionProvider"])
    except ModelDownloadDeadline:
        raise
    except Exception:
        return None


class StaticShapeReranker:
    """Cross-encoder reranker with provider-specific shape and precision:

    - **GPU** (CoreML/CUDA/ROCm/DirectML): the **FP16** export → ~107 ms/query (M2 Max CoreML, wave
      1p66v: a single ``RERANK_STATIC_BATCH``=40 pass covering the full candidate ceiling; was ~167 ms
      at the old shared 64-batch, which padded the 40-pool to 64).
    - **CPU** (no GPU available): the **INT8** export on ``CPUExecutionProvider`` (``ORT_ENABLE_ALL``),
      with one real query/passage per call on a static [1, 512] graph. The FP16 export is
      NOT used on the CPU EP (it fails to init at ``ORT_ENABLE_ALL`` — a SimplifiedLayerNormFusion cast bug).

    ``rerank(query, passages)`` returns one **raw relevance logit per passage** (the server applies a
    sigmoid). The cross-encoder graph (ms-marco-MiniLM = BERT; bge-reranker = XLM-RoBERTa) takes
    ``[input_ids, attention_mask]`` (± ``token_type_ids``); the feed is filtered to the actual inputs.

    A GPU provider in ``providers`` selects the FP16/GPU path; otherwise the INT8/CPU path. Callers use
    ``make_reranker`` rather than constructing directly.
    """

    def __init__(self, model_name: str, providers: Iterable[str]) -> None:
        import numpy as np  # noqa: F401  (import-time availability check)
        import onnxruntime as ort
        venv_bootstrap.disable_onnxruntime_telemetry(ort)
        from tokenizers import Tokenizer

        gpu = next((p for p in providers if p in GPU_PROVIDERS), None)
        if gpu == COREML_PROVIDER and not _coreml_static_probe_passes(
            model_name, "reranker"
        ):
            # Keep the unsafe native provider entirely out of the parent after an isolated
            # failure, including failures that happen while constructing InferenceSession.
            raise RuntimeError("isolated CoreML static reranker probe failed")
        so = ort.SessionOptions()
        so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL

        if gpu is not None:
            # GPU FP16 path.
            files = _resolve_model_files(model_name)
            if files is None:
                raise FileNotFoundError(f"No cached FP16 ONNX/tokenizer for reranker {model_name!r}")
            src_onnx, tok_path = files
            static_path, identity = _gpu_static_graph(
                model_name, src_onnx, tok_path, gpu, batch=RERANK_STATIC_BATCH, output_is_logit=True
            )
            provs: list = []
            if gpu == COREML_PROVIDER:
                coreml_cache = _coreml_cache_dir(model_name, static_path, ort.__version__, source_identity=identity)
                provs.append((COREML_PROVIDER, {
                    "ModelFormat": _COREML_FORMAT,
                    "MLComputeUnits": _COREML_UNITS,
                    "ModelCacheDirectory": str(coreml_cache),
                }))
            else:  # CUDA / ROCm / DirectML
                provs.append(gpu)
            provs.append("CPUExecutionProvider")
            self.provider = gpu
        else:
            # CPU INT8 path.
            files = _resolve_reranker_cpu_files(model_name)
            if files is None:
                raise FileNotFoundError(f"No cached INT8 ONNX/tokenizer for reranker {model_name!r}")
            src_onnx, tok_path = files
            # Pin the singleton graph; dynamic and static ORT graphs can differ.
            # Even empty padding rows change INT8 activation ranges and passage scores.
            static_path = _ONNX_CACHE / _safe(model_name) / f"rerank_cpu_int8_static_1x{STATIC_SEQ}.onnx"
            if not static_path.exists():
                build_static_onnx(src_onnx, str(static_path), output_is_logit=True, batch=1)
            provs = ["CPUExecutionProvider"]
            self.provider = "CPUExecutionProvider"

        self.model_name = model_name
        self.session = ort.InferenceSession(str(static_path), sess_options=so, providers=provs)
        self.input_names = [i.name for i in self.session.get_inputs()]
        self.output_name = self.session.get_outputs()[0].name
        self.tokenizer = Tokenizer.from_file(tok_path)
        self.tokenizer.enable_truncation(max_length=STATIC_SEQ)
        self.tokenizer.enable_padding(length=STATIC_SEQ)

    @property
    def batch_size(self) -> int:
        """Effective inference batch: independent CPU scores, static GPU throughput."""
        return 1 if self.provider == "CPUExecutionProvider" else RERANK_STATIC_BATCH

    def rerank(self, query: str, passages: Iterable[str], **_: object) -> list:
        """Return one raw relevance logit per passage, preserving input order."""
        import numpy as np

        docs = [p if isinstance(p, str) else str(p) for p in passages]
        scores: list = []
        batch = self.batch_size
        for start in range(0, len(docs), batch):
            chunk = docs[start:start + batch]
            real = len(chunk)
            pairs = [(query, d) for d in chunk]
            if real < batch:  # GPU batch padding only; CPU always has one real row.
                pairs = pairs + [(query, "")] * (batch - real)
            enc = self.tokenizer.encode_batch(pairs)
            feats = {
                "input_ids": np.array([e.ids for e in enc], dtype=np.int64),
                "attention_mask": np.array([e.attention_mask for e in enc], dtype=np.int64),
                "token_type_ids": np.array([e.type_ids for e in enc], dtype=np.int64),
            }
            feed = {n: feats[n] for n in self.input_names}   # roberta reranker omits token_type_ids
            out = np.asarray(self.session.run([self.output_name], feed)[0]).reshape(batch, -1)
            for r in range(real):
                scores.append(float(out[r, 0]))
        return scores

    def offloads_to_gpu(self, threshold: float = 1.5) -> bool:
        """True if a full rerank batch actually runs on the GPU (CPU near-idle). Mirrors the
        embedder probe; the first call pays the one-time CoreML compile (warmup)."""
        import time

        probe = ["warmup probe passage for reranker hardware offload measurement"] * RERANK_STATIC_BATCH
        self.rerank("warmup query", probe)  # warmup / compile
        wall0, cpu0 = time.time(), time.process_time()
        for _ in range(2):
            self.rerank("warmup query", probe)
        wall, cpu = time.time() - wall0, time.process_time() - cpu0
        return wall > 0 and (cpu / wall) < threshold


def _reranker_disabled() -> bool:
    """True when reranking is explicitly turned off — ``WAVEFOUNDRY_DISABLE_RERANKER`` (set by the
    test suite, and an operator opt-out). Distinct from ``WAVEFOUNDRY_EMBED_PROVIDER=cpu``, which now
    means "run the reranker on the CPU (INT8)", not "no reranker"."""
    return os.environ.get("WAVEFOUNDRY_DISABLE_RERANKER", "").strip().lower() in ("1", "true", "yes", "on")


def make_reranker(model_name: str, providers: Iterable[str]):
    """Return a ``StaticShapeReranker`` for this hardware, or ``None`` if reranking is disabled/unbuildable.

    GPU available → FP16 on the GPU (kept only if it actually offloads; a fragmented graph falls through
    to CPU). No GPU → INT8 on the CPU EP with independent passage scoring. ``WAVEFOUNDRY_DISABLE_RERANKER``
    forces ``None`` (tests / opt-out). Never raises — any build failure degrades to ``None`` (the caller
    then skips reranking → vector order).

    Wave 1p937 (corrected): resolve the GPU provider **identically to ``make_embedder``** —
    ``gpu = [providers ∩ GPU_PROVIDERS] or _available_gpu_providers()``. That shared resolution is
    what actually keeps the embedder and reranker on the same precision (ADR `1p92d`'s
    single-classification-drives-the-pipeline requirement): if the caller's list contains a GPU
    provider, use it; otherwise fall back to whatever GPU is AVAILABLE — exactly as ``make_embedder``
    does. This matters because ``_onnx_providers()`` / ``provider_policy.select_embedding_providers()``
    can return ``["CPUExecutionProvider"]`` even on a GPU machine (a conservative embedding-throughput
    probe), and ``make_embedder`` deliberately overrides that with the available GPU — so the reranker
    MUST apply the same override or the two split (embedder GPU-FP16, reranker CPU-INT8). The only way
    to force the reranker (and embedder) to CPU is ``WAVEFOUNDRY_EMBED_PROVIDER=cpu``, which makes
    ``_available_gpu_providers()`` return ``[]`` → both go CPU-INT8 together.
    """
    if _reranker_disabled():
        return None
    # NOTE: do NOT eagerly ``import onnx`` here — ``make_reranker`` runs in the long-lived MCP SERVER
    # process, which already has ``onnxruntime`` loaded; the protobuf-heavy ``onnx`` package is only
    # needed to BUILD the static graph (at prewarm, in a build subprocess). Warm cache → onnxruntime only.
    try:
        import onnxruntime  # noqa: F401
        venv_bootstrap.disable_onnxruntime_telemetry(onnxruntime)
        import tokenizers  # noqa: F401
    except ImportError:
        return None
    provider_list = list(providers)
    # Mirror make_embedder exactly: a GPU in the list wins; otherwise fall back to the available GPU
    # (NOT to CPU) so a CPU-only `_onnx_providers()` on a GPU machine still yields a GPU reranker,
    # matching the GPU embedder. `WAVEFOUNDRY_EMBED_PROVIDER=cpu` zeroes _available_gpu_providers().
    gpu = [p for p in provider_list if p in GPU_PROVIDERS] or _available_gpu_providers()
    if gpu:
        try:
            reranker = StaticShapeReranker(model_name, gpu + ["CPUExecutionProvider"])
            if reranker.offloads_to_gpu():
                return reranker
            # GPU graph didn't actually offload (fragmented) → fall through to the CPU INT8 path.
        except Exception:
            pass
    try:
        return StaticShapeReranker(model_name, ["CPUExecutionProvider"])  # CPU INT8
    except Exception:
        return None
