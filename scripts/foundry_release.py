"""Render and verify downstream pins for a versioned Foundry release."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

GIT_URL = "https://github.com/c-daly/logos.git"
IMAGE = "ghcr.io/c-daly/logos-foundry"
VERSION = r"[0-9]+\.[0-9]+\.[0-9]+"
SHA = r"[a-f0-9]{40}"
DIGEST = r"sha256:[a-f0-9]{64}"
IMAGE_PATTERN = re.compile(rf"{re.escape(IMAGE)}:({VERSION})(?:@({DIGEST}))?")
GIT_TABLE = re.compile(r"(?m)^\s*logos-foundry\s*=\s*\{[^}]+\}")
PROJECT_DEPENDENCY = re.compile(
    rf"((?i:logos-foundry)(?:[ \t]*\[[A-Za-z0-9_., \t-]*\])?"
    rf"[ \t]*@[ \t]*git\+{re.escape(GIT_URL)}@)v{VERSION}(?=[\s;\"']|$)"
)


class AlignmentError(ValueError):
    """Missing, malformed, or inconsistent release pin."""


def run(*args: str, cwd: Path | None = None) -> str:
    return subprocess.check_output(args, cwd=cwd, text=True).strip()


def declared_tags(manifest: str) -> list[str]:
    data = tomllib.loads(manifest)
    tags = []
    dependency = (
        data.get("tool", {})
        .get("poetry", {})
        .get("dependencies", {})
        .get("logos-foundry")
    )
    if dependency is not None:
        if not isinstance(dependency, dict) or dependency.get("git") != GIT_URL:
            raise AlignmentError(
                "logos-foundry Poetry dependency must be a Git tag pin"
            )
        tags.append(dependency.get("tag", ""))
    for dependency in data.get("project", {}).get("dependencies", []):
        if re.match(r"(?i)^logos-foundry(?:\s|\[|[<>=~!@]|$)", dependency):
            match = PROJECT_DEPENDENCY.match(dependency)
            if not match:
                raise AlignmentError(
                    "logos-foundry project dependency must be a Git tag pin"
                )
            tags.append(match.group(0).rsplit("@", 1)[1])
    if not tags or any(not re.fullmatch(rf"v{VERSION}", tag) for tag in tags):
        raise AlignmentError("missing or malformed logos-foundry version pin")
    return tags


def render_manifest(manifest: str, tag: str) -> str:
    declared_tags(manifest)  # reject malformed pins before editing either file

    def replace_table(match: re.Match[str]) -> str:
        return re.sub(
            rf'(\btag\s*=\s*["\'])v{VERSION}(["\'])', rf"\g<1>{tag}\2", match.group()
        )

    rendered = GIT_TABLE.sub(replace_table, manifest)
    rendered = PROJECT_DEPENDENCY.sub(rf"\g<1>{tag}", rendered)
    if any(declared != tag for declared in declared_tags(rendered)):
        raise AlignmentError("could not render every logos-foundry dependency pin")
    return rendered


def docker_pin(dockerfile: str) -> re.Match[str]:
    """Find the effective Foundry base default, including configurable FROM."""
    from_prefix = r"(?mi)^[ \t]*FROM[ \t]+(?:--platform=\S+[ \t]+)?"
    image = re.escape(IMAGE)
    direct = re.compile(rf"{from_prefix}({image}:\S+)")
    default = re.compile(rf"(?m)^[ \t]*ARG[ \t]+([A-Za-z_][A-Za-z0-9_]*)=({image}:\S+)")
    matches = [(match, 1) for match in direct.finditer(dockerfile)]
    for match in default.finditer(dockerfile):
        name = re.escape(match.group(1))
        if re.search(rf"{from_prefix}\$(?:\{{{name}\}}|{name})(?:\s|$)", dockerfile):
            matches.append((match, 2))
    if len(matches) != 1:
        raise AlignmentError("expected exactly one effective Foundry base image")
    match, group = matches[0]
    # Full match on the whole reference rejects a malformed digest and trailing data.
    ref_start, ref_end = match.span(group)
    pin = IMAGE_PATTERN.fullmatch(dockerfile, ref_start, ref_end)
    if pin is None:
        raise AlignmentError("malformed Foundry base image version or digest")
    return pin


def image_reference(tag: str, digest: str | None) -> str:
    return f"{IMAGE}:{tag[1:]}" + (f"@{digest}" if digest else "")


def render_dockerfile(dockerfile: str, tag: str, digest: str | None) -> str:
    pin = docker_pin(dockerfile)
    if pin.group(2) and not digest:
        raise AlignmentError("digest required when updating a digest-pinned base")
    return (
        dockerfile[: pin.start()]
        + image_reference(tag, digest)
        + dockerfile[pin.end() :]
    )


def locked_revision(lockfile: str, tag: str, *, require_version: bool = True) -> str:
    packages = [
        p
        for p in tomllib.loads(lockfile).get("package", [])
        if p["name"] == "logos-foundry"
    ]
    if len(packages) != 1:
        raise AlignmentError("expected exactly one logos-foundry locked package")
    package = packages[0]
    source = package.get("source", {})
    revision = source.get("resolved_reference", "")
    if (
        (require_version and package.get("version") != tag[1:])
        or source.get("type") != "git"
        or source.get("url") != GIT_URL
        or source.get("reference") != tag
        or not isinstance(revision, str)
        or not re.fullmatch(SHA, revision)
    ):
        raise AlignmentError(
            "Foundry lock version, tag, Git origin or resolved revision disagrees"
        )
    return revision


def release_revision(tag: str) -> str:
    ref = f"refs/tags/{tag}"
    refs = {
        ref_name: sha
        for sha, ref_name in (
            line.split("\t")
            for line in run("git", "ls-remote", GIT_URL, ref, ref + "^{}").splitlines()
        )
    }
    revision = refs.get(ref + "^{}", refs.get(ref, ""))
    if not re.fullmatch(SHA, revision):
        raise AlignmentError(f"Foundry release tag {tag} is unavailable")
    return revision


def verify_image(tag: str, digest: str, revision: str) -> None:
    ref = image_reference(tag, None)
    manifest = run("docker", "buildx", "imagetools", "inspect", ref)
    found = re.search(rf"(?m)^Digest:\s*({DIGEST})\s*$", manifest)
    if found is None or found.group(1) != digest:
        raise AlignmentError(
            "published Foundry version does not resolve to the pinned image digest"
        )
    exact = image_reference(tag, digest)
    run("docker", "pull", "--platform", "linux/amd64", exact)
    labels = (
        json.loads(
            run(
                "docker",
                "image",
                "inspect",
                "--format",
                "{{json .Config.Labels}}",
                exact,
            )
        )
        or {}
    )
    if (
        labels.get("org.opencontainers.image.revision") != revision
        or labels.get("org.opencontainers.image.version") != tag[1:]
    ):
        raise AlignmentError(
            "Foundry image OCI revision/version disagrees with the Git release"
        )
    installed = run(
        "docker",
        "run",
        "--rm",
        "--entrypoint",
        "python",
        exact,
        "-c",
        'from importlib.metadata import version; print(version("logos-foundry"))',
    )
    if installed != tag[1:]:
        raise AlignmentError(
            "installed Foundry image package version disagrees with the release"
        )


def check_alignment(repo: Path, dockerfile: str) -> None:
    tags = declared_tags((repo / "pyproject.toml").read_text())
    if len(set(tags)) != 1:
        raise AlignmentError("Foundry declared dependency tags disagree")
    tag = tags[0]
    pin = docker_pin((repo / dockerfile).read_text())
    digest = pin.group(2)
    if tag[1:] != pin.group(1) or digest is None:
        raise AlignmentError(
            "Foundry Docker base must match the dependency tag and pin a digest"
        )
    revision = locked_revision((repo / "poetry.lock").read_text(), tag)
    if release_revision(tag) != revision:
        raise AlignmentError("Foundry lock revision disagrees with the Git release tag")
    verify_image(tag, digest, revision)
    print(f"Foundry aligned: {tag} ({revision}), {digest}")


def prepare(repo: Path, tag: str, digest: str | None, ci_tag: str | None) -> None:
    manifest = repo / "pyproject.toml"
    dockerfile = repo / "Dockerfile"
    lock = repo / "poetry.lock"
    replacements = {manifest: render_manifest(manifest.read_text(), tag)}
    if dockerfile.is_file() and IMAGE in dockerfile.read_text():
        replacements[dockerfile] = render_dockerfile(
            dockerfile.read_text(), tag, digest
        )
    elif digest:
        raise AlignmentError("digest pin requires a Foundry base in Dockerfile")
    if ci_tag:
        for workflow in (repo / ".github/workflows").glob("*.yml"):
            original = workflow.read_text()
            updated = re.sub(
                r"(c-daly/logos/\.github/workflows/[^@\s]+@)[^\s\"']+",
                rf"\g<1>{ci_tag}",
                original,
            )
            if original != updated:
                replacements[workflow] = updated
    revision = release_revision(tag)
    if digest:
        verify_image(tag, digest, revision)
    # Preserve uncommitted inputs if resolution or verification fails midway.
    originals = {path: path.read_bytes() for path in replacements}
    originals[lock] = lock.read_bytes()
    try:
        for path, content in replacements.items():
            path.write_text(content)
        run("poetry", "lock", cwd=repo)
        run("poetry", "check", "--lock", cwd=repo)
        if (
            locked_revision(lock.read_text(), tag, require_version=digest is not None)
            != revision
        ):
            raise AlignmentError("resolved Foundry revision differs from Git release")
    except BaseException:
        for path, original_bytes in originals.items():
            path.write_bytes(original_bytes)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    checker = subparsers.add_parser("check")
    checker.add_argument("--repo-dir", type=Path, default=Path.cwd())
    checker.add_argument("--dockerfile", default="Dockerfile")
    updater = subparsers.add_parser("prepare")
    updater.add_argument("--repo-dir", type=Path, required=True)
    updater.add_argument("--tag", required=True)
    updater.add_argument("--image-digest")
    updater.add_argument("--ci-tag")
    args = parser.parse_args()
    try:
        if args.command == "check":
            check_alignment(args.repo_dir, args.dockerfile)
        else:
            if not re.fullmatch(rf"v{VERSION}", args.tag):
                raise AlignmentError("expected a version tag such as v0.7.5")
            if args.image_digest and not re.fullmatch(DIGEST, args.image_digest):
                raise AlignmentError("expected a sha256 image digest")
            prepare(args.repo_dir, args.tag, args.image_digest, args.ci_tag)
    except (AlignmentError, OSError, subprocess.CalledProcessError) as exc:
        print(f"Foundry release check failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
