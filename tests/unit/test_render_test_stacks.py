from pathlib import Path

import pytest

from infra.scripts.render_test_stacks import (
    REPOS_FILE,
    SERVICES_FILE,
    build_compose_doc,
    load_yaml,
    render_env,
    resolve_repo_configs,
)


@pytest.mark.parametrize("repo", ["apollo", "hermes", "logos", "sophia", "talos"])
def test_container_environment_matches_internal_service_ports(repo: str) -> None:
    cfg = resolve_repo_configs(load_yaml(REPOS_FILE), [repo])[repo]
    env = dict(
        line.split("=", 1)
        for line in render_env(cfg["env"], cfg["context"]).splitlines()
    )
    assert env["NEO4J_URI"] == "bolt://neo4j:7687"
    assert env["MILVUS_PORT"] == "19530"
    assert env["MILVUS_HEALTHCHECK"] == "http://milvus:9091/healthz"
    assert env["REDIS_HOST"] == "redis"
    assert env["REDIS_PORT"] == "6379"
    assert env["NEO4J_PASSWORD"] == "logosdev"
    if repo == "apollo":
        assert env["SOPHIA_IMAGE_TAG"] == "latest"
        assert env["HERMES_IMAGE_TAG"] == "latest"


def test_sophia_stack_ports_and_names_are_project_scoped() -> None:
    cfg = resolve_repo_configs(load_yaml(REPOS_FILE), ["sophia"])["sophia"]
    compose = build_compose_doc(
        load_yaml(SERVICES_FILE),
        cfg["context"],
        cfg["services"],
        cfg["overlays"],
        cfg["project_scoped"],
    )
    assert "name" not in compose["networks"]["default"]
    assert compose["name"] == "sophia-test"
    assert all(
        "container_name" not in service for service in compose["services"].values()
    )
    assert compose["services"]["neo4j"]["ports"] == [
        "${SOPHIA_TEST_NEO4J_HTTP_PORT:-7474}:7474",
        "${SOPHIA_TEST_NEO4J_BOLT_PORT:-7687}:7687",
    ]
    assert compose["services"]["neo4j"]["healthcheck"]["start_period"] == "60s"
    assert compose["services"]["neo4j"]["healthcheck"]["timeout"] == "10s"
    assert compose["services"]["milvus"]["ports"] == [
        "${SOPHIA_TEST_MILVUS_PORT:-47530}:19530",
        "${SOPHIA_TEST_MILVUS_METRICS_PORT:-47091}:9091",
    ]
    assert compose["services"]["redis"]["ports"] == [
        "127.0.0.1:${SOPHIA_TEST_REDIS_PORT:-6379}:6379"
    ]
    assert compose["services"]["milvus-minio"]["ports"] == [
        "127.0.0.1:${SOPHIA_TEST_MINIO_API_PORT:-47900}:9000",
        "127.0.0.1:${SOPHIA_TEST_MINIO_CONSOLE_PORT:-47901}:9001",
    ]


@pytest.mark.parametrize(
    ("repo", "prefix"), [("apollo", 27), ("hermes", 17), ("logos", 37), ("talos", 57)]
)
def test_repo_stack_has_independent_project_network_and_host_ports(
    repo: str, prefix: int
) -> None:
    cfg = resolve_repo_configs(load_yaml(REPOS_FILE), [repo])[repo]
    compose = build_compose_doc(
        load_yaml(SERVICES_FILE),
        cfg["context"],
        cfg["services"],
        cfg["overlays"],
        cfg["project_scoped"],
    )
    assert compose["name"] == f"{repo}-test"
    assert compose["networks"]["default"]["name"] == f"{repo}-test-network"
    assert compose["services"]["redis"]["ports"] == [
        f"127.0.0.1:${{{repo.upper()}_TEST_REDIS_PORT:-6379}}:6379"
    ]
    assert compose["services"]["neo4j"]["ports"] == [
        f"${{{repo.upper()}_TEST_NEO4J_HTTP_PORT:-{prefix}474}}:7474",
        f"${{{repo.upper()}_TEST_NEO4J_BOLT_PORT:-{prefix}687}}:7687",
    ]
    assert compose["services"]["milvus"]["ports"] == [
        f"${{{repo.upper()}_TEST_MILVUS_PORT:-{prefix}530}}:19530",
        f"${{{repo.upper()}_TEST_MILVUS_METRICS_PORT:-{prefix}091}}:9091",
    ]
    assert compose["services"]["milvus-minio"]["ports"] == [
        f"127.0.0.1:${{{repo.upper()}_TEST_MINIO_API_PORT:-{prefix}900}}:9000",
        f"127.0.0.1:${{{repo.upper()}_TEST_MINIO_CONSOLE_PORT:-{prefix}901}}:9001",
    ]


def test_copy_destination_checkout(tmp_path: Path) -> None:
    from infra.scripts.copy_test_stacks import copy_repo

    cfg = resolve_repo_configs(load_yaml(REPOS_FILE), ["sophia"])["sophia"]
    assert not copy_repo("sophia", cfg, check_only=True, destination=tmp_path)
    assert not copy_repo("sophia", cfg, check_only=False, destination=tmp_path)
    assert copy_repo("sophia", cfg, check_only=True, destination=tmp_path)
    assert (tmp_path / "containers/.env.test").is_file()
