"""Regression checks for lifecycle isolation in the E2E shell runner."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
RUNNER = ROOT / "tests/e2e/run_e2e.sh"


@pytest.fixture
def fake_commands(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Execute shell code using controlled command doubles, never a live stack."""
    monkeypatch.setenv("PATH", f"{tmp_path}:{os.environ['PATH']}")
    for name in (
        "DOCKER_CONTEXT",
        "DOCKER_HOST",
        "DOCKER_COMPOSE_FILE",
        "DOCKER_COMPOSE_ENV_FILE",
        "RUN_M4_E2E",
        "RUN_P2_E2E",
        "REDIS_HOST",
        "REDIS_PORT",
        "REDIS_DB",
        "REDIS_PASSWORD",
        "REDIS_URL",
        "LOGOS_E2E_STORE_MARKER",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("DOCKER_HOST", "unix:///test-docker.sock")
    return tmp_path


def command(directory: Path, name: str, body: str) -> None:
    path = directory / name
    path.write_text(f"#!/bin/bash\n{body}\n")
    path.chmod(0o755)


def run(*args: str, script: Path = RUNNER) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(script), *args], capture_output=True, text=True, check=False
    )


def test_attached_runner_forwards_environment_selection_and_exit_code(
    fake_commands: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env_file = fake_commands / "unsafe.env"
    env_file.write_text("exit 93\n")
    monkeypatch.setenv("DOCKER_COMPOSE_ENV_FILE", str(env_file))
    monkeypatch.setenv("RUN_M4_E2E", "1")
    monkeypatch.setenv("NEO4J_URI", "bolt://127.0.0.1:43687")
    monkeypatch.setenv("MILVUS_HOST", "127.0.0.1")
    monkeypatch.setenv("SOPHIA_URL", "http://127.0.0.1:43700")
    monkeypatch.setenv("LOGOS_E2E_STORE_MARKER", "isolated-test-life")
    command(fake_commands, "docker", "exit 94")
    command(
        fake_commands,
        "poetry",
        'printf "%s\\n" "$NEO4J_URI" "$MILVUS_HOST" "$SOPHIA_URL" '
        '"$LOGOS_E2E_STORE_MARKER" "$@"\nexit 17',
    )

    result = run("run", "tests/e2e/test_cognitive_loop_smoke.py", "-k", "two words")

    assert result.returncode == 17
    assert result.stdout.splitlines() == [
        "bolt://127.0.0.1:43687",
        "127.0.0.1",
        "http://127.0.0.1:43700",
        "isolated-test-life",
        "run",
        "pytest",
        "-v",
        "tests/e2e/test_cognitive_loop_smoke.py",
        "-k",
        "two words",
    ]


def test_attached_wrapper_defaults_to_e2e(fake_commands: Path) -> None:
    command(fake_commands, "docker", "exit 94")
    command(fake_commands, "poetry", 'printf "%s\\n" "$@"')

    result = run("run", script=ROOT / "scripts/test_e2e.sh")

    assert result.returncode == 0
    assert result.stdout.splitlines() == ["run", "pytest", "-v", "tests/e2e/"]


def test_standalone_start_does_not_stop_conflicting_services(
    fake_commands: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    trace = fake_commands / "calls"
    monkeypatch.setenv("COMMAND_TRACE", str(trace))
    command(fake_commands, "lsof", 'echo lsof >> "$COMMAND_TRACE"')
    command(fake_commands, "fuser", 'echo fuser >> "$COMMAND_TRACE"')
    command(
        fake_commands,
        "docker",
        'printf "%s\\n" "$*" >> "$COMMAND_TRACE"\nexit 19',
    )

    result = run("up")

    assert result.returncode == 19
    calls = trace.read_text().splitlines()
    assert len(calls) == 1
    assert calls[0].startswith("compose ")
    assert "up -d --wait --wait-timeout" in calls[0]


def test_standalone_status_uses_compose_published_endpoints(
    fake_commands: Path,
) -> None:
    command(
        fake_commands,
        "docker",
        """case "$*" in
    *"port neo4j 7687") echo "0.0.0.0:43687" ;;
    *"port milvus 19530") echo "192.0.2.10:43530" ;;
    *"port milvus 9091") echo "192.0.2.11:43091" ;;
    *"ps -q neo4j") echo "graph-container" ;;
    *"ps -q milvus") echo "vector-container" ;;
    *) exit 0 ;;
esac""",
    )
    command(fake_commands, "curl", '[[ "$*" == *"http://192.0.2.11:43091/healthz" ]]')

    result = run("status")

    assert result.returncode == 0
    assert "Neo4j (bolt://127.0.0.1:43687)" in result.stdout
    assert "Milvus (192.0.2.10:43530)" in result.stdout
    assert result.stdout.count("Healthy") == 2


def test_remote_daemon_cannot_seed_local_ports(
    fake_commands: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DOCKER_HOST", "ssh://remote-host")
    command(fake_commands, "docker", "exit 94")
    command(fake_commands, "poetry", "exit 95")

    result = run("test")

    assert result.returncode == 1
    assert "require a local Docker daemon" in result.stderr


@pytest.fixture
def runner_copy(fake_commands: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Exercise standalone app startup without any real launcher or seeder."""
    repo = fake_commands / "repo"
    runner = repo / "tests/e2e/run_e2e.sh"
    runner.parent.mkdir(parents=True)
    shutil.copy2(RUNNER, runner)
    (runner.parent / "stack/logos").mkdir(parents=True)
    (runner.parent / "stack/logos/.env.test").touch()
    for directory in (repo / "scripts", repo / "infra"):
        directory.mkdir()
    trace = fake_commands / "app-calls"
    monkeypatch.setenv("APP_TRACE", str(trace))
    command(repo / "infra", "init_milvus.sh", 'echo seed-milvus >> "$APP_TRACE"')
    command(
        repo / "scripts",
        "start_services.sh",
        'printf "%s %s %s %s\\n" "$1" "$REDIS_HOST:$REDIS_PORT" "$REDIS_URL" '
        '"${OTEL_SDK_DISABLED:-unset}" >> "$APP_TRACE"',
    )
    command(
        fake_commands,
        "docker",
        """case "$*" in
    *"config --services") printf "neo4j\\nmilvus\\n%s" "${TEST_COMPOSE_REDIS:-}" ;;
    *"port neo4j 7687") echo "0.0.0.0:43687" ;;
    *"port milvus 19530") echo "0.0.0.0:43530" ;;
    *"port milvus 9091") echo "0.0.0.0:43091" ;;
    *"port redis 6379") echo "127.0.0.1:43379" ;;
    *"ps -q neo4j") echo "graph-container" ;;
    *"ps -q milvus") echo "vector-container" ;;
    *) exit 0 ;;
esac""",
    )
    command(
        fake_commands,
        "poetry",
        """if [[ "$1 $2" == "run python" ]]; then
    printf "check %s %s\\n" "${@: -1}" "$REDIS_HOST:$REDIS_PORT" >> "$APP_TRACE"
    if [[ "${REFUSE_REDIS:-0}" == 1 ]]; then exit 21; fi
    printf "redis://%s:%s/%s\\n" "$REDIS_HOST" "$REDIS_PORT" "$REDIS_DB"
else
    printf "%s\\n" "$2" >> "$APP_TRACE"
fi""",
    )
    monkeypatch.setenv("RUN_M4_E2E", "1")
    return runner


def test_missing_redis_target_prevents_app_start(
    runner_copy: Path, fake_commands: Path
) -> None:
    result = run("test", script=runner_copy)

    assert result.returncode == 1
    assert "disposable Redis" in result.stderr
    assert not (fake_commands / "app-calls").exists()


def test_external_redis_must_pass_marker_verification(
    runner_copy: Path, fake_commands: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("REDIS_HOST", "127.0.0.1")
    monkeypatch.setenv("REDIS_PORT", "44379")
    monkeypatch.setenv("LOGOS_E2E_STORE_MARKER", "expected-marker")
    monkeypatch.setenv("REFUSE_REDIS", "1")

    result = run("test", script=runner_copy)

    assert result.returncode == 21
    assert (fake_commands / "app-calls").read_text().splitlines() == [
        "check 1 127.0.0.1:44379"
    ]


@pytest.mark.parametrize("owned", [False, True])
def test_app_start_uses_verified_redis_fields_and_url(
    runner_copy: Path,
    fake_commands: Path,
    monkeypatch: pytest.MonkeyPatch,
    owned: bool,
) -> None:
    monkeypatch.setenv("REDIS_HOST", "127.0.0.1")
    monkeypatch.setenv("REDIS_PORT", "44379")
    monkeypatch.setenv("REDIS_URL", "redis://wrong-host:6379/0")
    monkeypatch.setenv("LOGOS_E2E_STORE_MARKER", "expected-marker")
    monkeypatch.delenv("OTEL_SDK_DISABLED", raising=False)
    if owned:
        monkeypatch.setenv("TEST_COMPOSE_REDIS", "redis")

    result = run("test", script=runner_copy)

    assert result.returncode == 0, result.stderr
    calls = (fake_commands / "app-calls").read_text().splitlines()
    port = "43379" if owned else "44379"
    endpoint = f"127.0.0.1:{port}"
    assert calls == [
        f"check {int(not owned)} {endpoint}",
        "logos-seed-hcg",
        "seed-milvus",
        f"start {endpoint} redis://{endpoint}/0 true",
        "pytest",
        f"stop {endpoint} redis://{endpoint}/0 unset",
    ]


def test_app_launcher_does_not_own_shared_collector(
    fake_commands: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ordinary start is independent, and even opt-in startup never owns stop."""
    launcher = fake_commands / "repo/scripts/start_services.sh"
    launcher.parent.mkdir(parents=True)
    shutil.copy2(ROOT / "scripts/start_services.sh", launcher)
    collector_dir = fake_commands / "collector"
    collector_dir.mkdir()
    trace = fake_commands / "collector-calls"
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.delenv("LOGOS_START_SERVICES_MANAGE_OTEL", raising=False)
    monkeypatch.setenv("LOGOS_OTEL_DIR", str(collector_dir))
    monkeypatch.setenv("COLLECTOR_TRACE", str(trace))
    command(collector_dir, "start.sh", 'echo start >> "$COLLECTOR_TRACE"')
    command(fake_commands, "docker", 'echo docker "$*" >> "$COLLECTOR_TRACE"')
    command(fake_commands, "ss", "exit 0")

    help_text = run("help", script=launcher).stdout
    assert "LOGOS_START_SERVICES_MANAGE_OTEL=1" in help_text
    assert "leaves the shared collector running" in help_text
    assert run("start", script=launcher).returncode == 0
    assert not trace.exists()

    monkeypatch.setenv("LOGOS_START_SERVICES_MANAGE_OTEL", "1")
    assert run("start", script=launcher).returncode == 0
    assert run("stop", script=launcher).returncode == 0
    assert trace.read_text().splitlines() == ["start"]
