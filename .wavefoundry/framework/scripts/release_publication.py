"""Publisher-side draft qualification and immutable release verification."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import subprocess_util


def command(root: Path, *argv: str) -> str:
    try:
        result = subprocess_util.isolated_run(list(argv), cwd=str(root), check=False, capture_output=True,
                                              text=True)
    except OSError as exc:
        raise RuntimeError(f"could not run {argv[0]}: {exc}") from exc
    if result.returncode:
        raise RuntimeError(f"{' '.join(argv[:4])} failed: {result.stderr.strip()}")
    return result.stdout.strip()


def _json(root: Path, *argv: str):
    try:
        return json.loads(command(root, *argv))
    except ValueError as exc:
        raise RuntimeError(f"invalid JSON from {' '.join(argv[:4])}") from exc


def origin_repository(root: Path) -> str:
    origin = command(root, "git", "remote", "get-url", "--push", "origin")
    match = re.fullmatch(r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)"
                         r"([\w.-]+/[\w.-]+?)(?:\.git)?/?", origin)
    if not match:
        raise RuntimeError("official release requires a GitHub origin push URL")
    return match.group(1)


def preflight(root: Path, repository: str) -> None:
    for operation in ("verify", "verify-asset"):
        usage = command(root, "gh", "release", operation, "--help")
        if f"gh release {operation} " not in usage:
            raise RuntimeError(f"publisher GitHub CLI lacks release {operation}; upgrade gh before publication")
    settings_path = f"repos/{repository}/immutable-releases"
    try:
        settings = _json(root, "gh", "api", "--hostname", "github.com", settings_path)
    except RuntimeError as exc:
        raise RuntimeError(f"could not confirm immutable releases for {repository}; the repository "
                           f"owner must enable them and the publisher needs read access: {exc}") from exc
    if not isinstance(settings, dict) or settings.get("enabled") is not True:
        raise RuntimeError(f"repository owner must enable immutable releases for {repository} before publication")
    role = command(root, "gh", "repo", "view", f"github.com/{repository}", "--json",
                   "viewerPermission", "--jq", ".viewerPermission")
    if role not in {"ADMIN", "MAINTAIN", "WRITE"}:
        raise RuntimeError(f"publisher requires release write access to {repository}; viewerPermission={role}")


def _digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _unique_fields(pairs):
    fields = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError(f"duplicate field {key!r}")
        fields[key] = value
    return fields


def validate_candidate(root: Path, manifest_path: Path, tag: str, repo: str):
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"), object_pairs_hook=_unique_fields)
    except (ValueError, OSError) as exc:
        raise RuntimeError(f"cannot read retained candidate manifest: {exc}") from exc
    if not isinstance(manifest, dict) or set(manifest) != {"repository", "tag", "stamp_commit", "assets"}:
        raise RuntimeError("invalid retained candidate manifest fields")
    stamp = manifest["stamp_commit"]
    if (manifest["tag"] != tag or manifest["repository"] != repo or not isinstance(stamp, str)
            or not re.fullmatch(r"[a-f0-9]{40}", stamp)):
        raise RuntimeError("candidate does not match the requested repository, stamp and tag")
    expected = manifest["assets"]
    if not isinstance(expected, dict) or not expected:
        raise RuntimeError("candidate must declare the lean archive, model companion and SHA256SUMS")
    version = command(root, "git", "show", f"{stamp}:.wavefoundry/framework/VERSION")
    build = re.fullmatch(re.escape(tag.removeprefix("v")) + r"\+([A-Za-z0-9]+)", version)
    if not build:
        raise RuntimeError("candidate tag and committed framework VERSION disagree")
    lean = f"wavefoundry-{tag[1:]}.{build.group(1)}.zip"
    combined = lean[:-4] + ".with-models.zip"
    models = _json(root, "git", "show", f"{stamp}:.wavefoundry/framework/model-set-verification-manifest.json")
    model_set = models.get("model_set_version") if isinstance(models, dict) else None
    if not isinstance(model_set, str) or not re.fullmatch(r"[0-9]+(?:\.[0-9]+)*", model_set):
        raise RuntimeError("invalid model-set version in the intended stamp")
    required = {lean, f"wavefoundry-models-{model_set}.zip", "SHA256SUMS"}
    if set(expected) not in (required, required | {combined}):
        raise RuntimeError(f"candidate asset set must contain {', '.join(sorted(required))} and optionally {combined}")
    paths = {}
    for name, row in expected.items():
        if (not isinstance(row, dict) or set(row) != {"path", "sha256"} or not isinstance(row["path"], str)
                or not isinstance(row["sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", row["sha256"])):
            raise RuntimeError(f"invalid path or SHA-256 record for candidate asset {name}")
        path = Path(row["path"])
        if (not path.is_absolute() or path.name != name or not path.is_file()
                or path != path.resolve()):
            raise RuntimeError(f"expected a canonical absolute path to the retained file {name}")
        if _digest(path) != row["sha256"]:
            raise RuntimeError(f"local candidate bytes changed: {name}; restore the original verified bytes")
        paths[name] = path
    checksum_content = "".join(f"{expected[n]['sha256']}  {n}\n" for n in sorted(expected) if n != "SHA256SUMS")
    if paths["SHA256SUMS"].read_bytes() != checksum_content.encode("ascii"):
        raise RuntimeError("retained SHA256SUMS does not match the complete candidate asset set and digests")
    for archive in (lean, combined):
        if archive in paths and candidate_commit(root, tag, paths[archive]) != stamp:
            raise RuntimeError(f"{archive} provenance or local tag differs from the retained stamp commit")
    return manifest, paths


def finish(root: Path, manifest_path: Path, tag: str) -> None:
    """Resume only the retained candidate. A published release takes the read-only branch."""
    repo = origin_repository(root)
    manifest, paths = validate_candidate(root, manifest_path, tag, repo)
    base = f"repos/{repo}"
    gh_repo = ["--repo", f"github.com/{repo}"]
    api = ["gh", "api", "--hostname", "github.com"]
    expected = manifest["assets"]
    commit = command(root, *api, f"{base}/commits/{tag}", "--jq", ".sha")
    if commit != manifest["stamp_commit"]:
        raise RuntimeError(f"remote tag {tag} points at {commit}; expected stamp {manifest['stamp_commit']}")
    fields = "tagName,databaseId,isDraft,isImmutable,url"
    def state():
        view = _json(root, "gh", "release", "view", tag, *gh_repo, "--json", fields)
        if not isinstance(view, dict) or view.get("tagName") != tag or type(view.get("databaseId")) is not int:
            raise RuntimeError(f"remote release identity differs from candidate {tag}")
        return view

    def compare_assets(release):
        pages = _json(root, *api, "--paginate", "--slurp",
                      f"{base}/releases/{release['databaseId']}/assets?per_page=100")
        seen = set()
        for page in pages:
            for row in page:
                name = row["name"]
                if (name in seen or name not in expected or row["state"] != "uploaded"
                        or row.get("digest") != "sha256:" + expected[name]["sha256"]):
                    raise RuntimeError(f"unexpected, incomplete or changed hosted asset: {name}")
                seen.add(name)
        return sorted(expected.keys() - seen)

    release = state()
    if release["isDraft"] is True:
        try:
            preflight(root, repo)
            missing = compare_assets(release)
            if missing:
                command(root, "gh", "release", "upload", tag, *gh_repo, *[str(paths[n]) for n in missing])
            if compare_assets(release):
                raise RuntimeError("draft still lacks expected assets")
            command(root, "gh", "release", "edit", tag, *gh_repo, "--draft=false", "--verify-tag")
            release = state()
        except RuntimeError as exc:
            raise RuntimeError(f"draft publication incomplete or unconfirmed; inspect the existing release: {exc}") from exc
    if release["isDraft"] is not False or release["isImmutable"] is not True:
        raise RuntimeError("published immutable state could not be verified; inspect repository settings and release")
    try:
        missing = compare_assets(release)
        if missing:
            raise RuntimeError(f"missing published assets: {', '.join(missing)}")
        if command(root, *api, f"{base}/commits/{tag}", "--jq", ".sha") != manifest["stamp_commit"]:
            raise RuntimeError("immutable release tag differs from the intended stamp commit")
        command(root, "gh", "release", "verify", tag, *gh_repo)
        for path in paths.values():
            command(root, "gh", "release", "verify-asset", tag, str(path), *gh_repo)
    except RuntimeError as exc:
        raise RuntimeError(f"published, awaiting verification: {exc}") from exc
    print(f"Verified immutable release {tag} at {release['url']} ({len(paths)} attested assets)")


def candidate_commit(root: Path, tag: str, archive: Path) -> str:
    """Bind the clean source recorded by the pack to the tag's stamp commit."""
    import zipfile

    stamp = command(root, "git", "rev-parse", f"{tag}^{{commit}}")
    parent = command(root, "git", "rev-parse", f"{stamp}^")
    try:
        with zipfile.ZipFile(archive) as pack:
            provenance = json.loads(pack.read(".wavefoundry/framework/BUILD-PROVENANCE.json"))
            version = pack.read(".wavefoundry/framework/VERSION").decode("utf-8").strip()
    except (OSError, KeyError, ValueError, zipfile.BadZipFile) as exc:
        raise RuntimeError(f"could not read release candidate provenance: {exc}") from exc
    stamped_version = command(root, "git", "show", f"{stamp}:.wavefoundry/framework/VERSION")
    if (not isinstance(provenance, dict) or provenance.get("source_commit") != parent or provenance.get("release_tag") != tag
            or provenance.get("source_tree_clean") is not True or stamped_version != version
            or provenance.get("release_version") != version):
        raise RuntimeError("candidate provenance, version or source parent differs from intended stamp commit")
    return stamp
