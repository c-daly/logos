import json
import subprocess
from pathlib import Path

import pytest
import yaml

from scripts import foundry_release as release

OLD = "v0.7.4"
TAG = "v0.7.5"
REVISION = "1" * 40
DIGEST = "sha256:" + "a" * 64
OLD_DIGEST = "sha256:" + "b" * 64
MANIFEST = f"""[project]
dependencies = [
    "logos-foundry @ git+{release.GIT_URL}@{OLD}",
    "logos-sophia-sdk @ git+{release.GIT_URL}@{OLD}#subdirectory=sdk/python",
]

[tool.poetry.dependencies]
logos-foundry = {{ git = "{release.GIT_URL}", tag = "{OLD}" }}
logos-sophia-sdk = {{ git = "{release.GIT_URL}", tag = "{OLD}" }}
"""
DOCKERFILE = (
    f"ARG FOUNDRY_BASE={release.IMAGE}:0.7.4@{OLD_DIGEST}\nFROM ${{FOUNDRY_BASE}}\n"
)
LOCK = f"""[[package]]
name = "logos-foundry"
version = "{TAG[1:]}"
[package.source]
type = "git"
url = "{release.GIT_URL}"
reference = "{TAG}"
resolved_reference = "{REVISION}"
"""


def test_render_both_dependency_forms_without_changing_other_packages() -> None:
    rendered = release.render_manifest(MANIFEST, TAG)
    assert release.declared_tags(rendered) == [TAG, TAG]
    assert (
        f'logos-sophia-sdk = {{ git = "{release.GIT_URL}", tag = "{OLD}" }}' in rendered
    )
    assert f"logos-sophia-sdk @ git+{release.GIT_URL}@{OLD}#subdirectory=" in rendered


@pytest.mark.parametrize("extras", ["[test]", "[test, otel]", " [test,otel]"])
def test_render_project_dependency_preserves_extras_and_marker(extras: str) -> None:
    dependency = f"logos-foundry{extras} @ git+{release.GIT_URL}@{OLD} ; python_version >= '3.12'"
    manifest = f'[project]\ndependencies = ["{dependency}"]\n'
    assert release.declared_tags(manifest) == [OLD]
    rendered = release.render_manifest(manifest, TAG)
    assert rendered == manifest.replace(f"@{OLD}", f"@{TAG}")
    assert release.declared_tags(rendered) == [TAG]


def test_docker_pin_renders_digest_and_tag_together() -> None:
    result = release.render_dockerfile(DOCKERFILE, TAG, DIGEST)
    assert f"{release.IMAGE}:0.7.5@{DIGEST}" in result
    assert OLD_DIGEST not in result
    assert "FROM ${FOUNDRY_BASE}" in result
    result = release.render_dockerfile(f"FROM {release.IMAGE}:0.7.4\n", TAG, DIGEST)
    assert result == f"FROM {release.IMAGE}:0.7.5@{DIGEST}\n"
    with pytest.raises(release.AlignmentError, match="digest required"):
        release.render_dockerfile(DOCKERFILE, TAG, None)
    with pytest.raises(release.AlignmentError):
        release.docker_pin(DOCKERFILE.replace(OLD_DIGEST, "sha256:foo"))


@pytest.mark.parametrize("platform", ["linux/amd64", "$TARGETPLATFORM"])
@pytest.mark.parametrize("use_arg", [True, False])
def test_platform_qualified_docker_base_is_verified_and_rendered(
    platform: str, use_arg: bool
) -> None:
    prefix = f"FROM --platform={platform} "
    if use_arg:
        dockerfile = f"ARG FOUNDRY_BASE={release.IMAGE}:0.7.4@{OLD_DIGEST}\n{prefix}${{FOUNDRY_BASE}} AS runtime\n"
    else:
        dockerfile = f"{prefix}{release.IMAGE}:0.7.4@{OLD_DIGEST} AS runtime\n"
    pin = release.docker_pin(dockerfile)
    assert pin.groups() == ("0.7.4", OLD_DIGEST)
    updated = release.render_dockerfile(dockerfile, TAG, DIGEST)
    assert updated == dockerfile.replace(f"0.7.4@{OLD_DIGEST}", f"0.7.5@{DIGEST}")
    assert release.docker_pin(updated).groups() == ("0.7.5", DIGEST)


def test_strict_foundry_alignment_input_enables_job() -> None:
    workflow = yaml.safe_load(
        Path(".github/workflows/reusable-standard-ci.yml").read_text()
    )
    assert workflow["jobs"]["check-foundry-alignment"]["if"] == (
        "inputs.check_foundry_alignment || inputs.require_foundry_digest"
    )


def write_candidate(repo: Path) -> None:
    (repo / "pyproject.toml").write_text(release.render_manifest(MANIFEST, TAG))
    (repo / "Dockerfile").write_text(release.render_dockerfile(DOCKERFILE, TAG, DIGEST))
    (repo / "poetry.lock").write_text(LOCK)


def test_check_alignment_requires_image_pinned_and_locked_revision(
    tmp_path, monkeypatch
) -> None:
    write_candidate(tmp_path)
    monkeypatch.setattr(release, "release_revision", lambda tag: REVISION)
    called = []
    monkeypatch.setattr(release, "verify_image", lambda *args: called.append(args))
    release.check_alignment(tmp_path, "Dockerfile")
    assert called == [(TAG, DIGEST, REVISION)]
    (tmp_path / "Dockerfile").write_text(f"FROM {release.IMAGE}:0.7.5\n")
    with pytest.raises(release.AlignmentError, match="pin a digest"):
        release.check_alignment(tmp_path, "Dockerfile")
    write_candidate(tmp_path)
    (tmp_path / "poetry.lock").write_text(LOCK.replace(REVISION, "2" * 40))
    with pytest.raises(release.AlignmentError, match="lock revision"):
        release.check_alignment(tmp_path, "Dockerfile")
    write_candidate(tmp_path)
    (tmp_path / "poetry.lock").write_text(
        LOCK.replace('version = "0.7.5"', 'version = "0.7.4"')
    )
    with pytest.raises(release.AlignmentError, match="lock version"):
        release.check_alignment(tmp_path, "Dockerfile")


@pytest.mark.parametrize(
    "bad_field", [None, "digest", "revision", "version", "installed"]
)
def test_verify_image_checks_actual_identity(
    monkeypatch, bad_field: str | None
) -> None:
    def fake_run(*args, **kwargs):
        if args[:4] == ("docker", "buildx", "imagetools", "inspect"):
            return f"Name: {release.IMAGE}:0.7.5\nDigest: {OLD_DIGEST if bad_field == 'digest' else DIGEST}"
        if args[:2] == ("docker", "pull"):
            assert args[-1].endswith("@" + DIGEST)
            return ""
        if args[:3] == ("docker", "image", "inspect"):
            return json.dumps(
                {
                    "org.opencontainers.image.revision": (
                        "2" * 40 if bad_field == "revision" else REVISION
                    ),
                    "org.opencontainers.image.version": (
                        "0.7.4" if bad_field == "version" else "0.7.5"
                    ),
                }
            )
        if args[:2] == ("docker", "run"):
            return "0.7.4" if bad_field == "installed" else "0.7.5"
        raise AssertionError(args)

    monkeypatch.setattr(release, "run", fake_run)
    if bad_field:
        with pytest.raises(release.AlignmentError):
            release.verify_image(TAG, DIGEST, REVISION)
    else:
        release.verify_image(TAG, DIGEST, REVISION)


def test_preparation_restores_files_when_locking_fails(tmp_path, monkeypatch) -> None:
    originals = {
        "pyproject.toml": MANIFEST,
        "Dockerfile": DOCKERFILE,
        "poetry.lock": "old lock",
    }
    for name, content in originals.items():
        (tmp_path / name).write_text(content)
    monkeypatch.setattr(release, "release_revision", lambda tag: REVISION)
    monkeypatch.setattr(release, "verify_image", lambda *args: None)

    def fail_lock(*args, cwd=None):
        assert (cwd / "Dockerfile").read_text().endswith("FROM ${FOUNDRY_BASE}\n")
        assert f"@{DIGEST}" in (cwd / "Dockerfile").read_text()
        (cwd / "poetry.lock").write_text("partial lock")
        raise subprocess.CalledProcessError(1, args)

    monkeypatch.setattr(release, "run", fail_lock)
    with pytest.raises(subprocess.CalledProcessError):
        release.prepare(tmp_path, TAG, DIGEST, None)
    for name, content in originals.items():
        assert (tmp_path / name).read_text() == content


@pytest.mark.parametrize(
    "event,ref,stable,variant,override,release_tag,expected",
    [
        ("push", "refs/heads/main", True, "", "", "", ["1234567", "latest"]),
        ("push", "refs/heads/other", True, "", "", "", ["1234567"]),
        (
            "release",
            "refs/tags/v0.7.5",
            True,
            "",
            "",
            TAG,
            ["0.7.5", "v0.7.5", "latest"],
        ),
        ("push", "refs/heads/main", False, "ml", "", "", ["1234567-ml", "ml-latest"]),
        ("push", "refs/heads/other", False, "ml", "", "", ["1234567-ml"]),
        (
            "release",
            "refs/tags/v0.7.5",
            False,
            "ml",
            "",
            TAG,
            ["0.7.5-ml", "v0.7.5-ml", "ml-latest"],
        ),
        ("release", "refs/tags/v0.7.4", True, "", "", OLD, None),
        ("release", "refs/tags/v0.7.5", True, "", "custom", TAG, None),
        ("push", "refs/heads/main", False, "", "custom", "", ["custom"]),
        ("push", "refs/heads/main", False, "", "", "", ["0.7.5", "latest"]),
        ("release", "refs/tags/v0.7.5", False, "", "", TAG, ["v0.7.5", "latest"]),
    ],
)
def test_actual_publish_workflow_tag_step(
    tmp_path, event, ref, stable, variant, override, release_tag, expected
):
    workflow = yaml.safe_load(
        Path(".github/workflows/reusable-publish.yml").read_text()
    )
    step = next(
        item
        for item in workflow["jobs"]["publish"]["steps"]
        if item.get("id") == "tags"
    )
    output = tmp_path / "output"
    env = {
        "REGISTRY": "ghcr.io",
        "OWNER": "c-daly",
        "IMAGE": "logos-foundry",
        "VERSION": "0.7.5",
        "TAG_OVERRIDE": override,
        "STABLE_RELEASE_TAGS": str(stable).lower(),
        "RELEASE_VARIANT": variant,
        "EVENT": event,
        "REF": ref,
        "REVISION": "1234567" + "0" * 33,
        "RELEASE_TAG": release_tag,
        "GITHUB_OUTPUT": str(output),
    }
    result = subprocess.run(
        ["/bin/bash", "-e", "-c", step["run"]], env=env, check=False
    )
    if expected is None:
        assert result.returncode != 0
    else:
        assert result.returncode == 0
        lines = dict(line.split("=", 1) for line in output.read_text().splitlines())
        assert lines["tags"] == ",".join(f"{release.IMAGE}:{tag}" for tag in expected)
