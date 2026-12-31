import subprocess
from unittest import mock

import pytest

from airflow_code_editor.git import is_readonly_git_command
from airflow_code_editor.utils import AIRFLOW_MAJOR_VERSION


@pytest.mark.parametrize(
    "args",
    [
        ["commit", "--allow-empty", "-m", "message"],
        ["rm-local", "dag.py"],
        ["mv-local", "a", "b"],
        ["log", "-1", "--format=content", "--output=dag.py"],
        ["show", "--output=/tmp/out"],
        ["diff", "--output", "dag.py"],
        ["log", "-o", "dag.py"],
        ["log", "--out=dag.py"],
        ["log", "--ext-diff"],
        ["show", "--textconv"],
        ["log", "--exec=command"],
        ["log", "-c", "core.pager=command"],
        ["log", "--config=key=value"],
        ["for-each-ref", "--shell", "--output=dag.py"],
        ["cat-file", "--filters", "HEAD:file"],
        ["log", "--", "--output=dag.py"],
        ["log", 1],
        "log",
        [],
    ],
)
def test_unsafe_git_commands_are_not_readonly(args):
    assert not is_readonly_git_command(args)


@pytest.mark.parametrize(
    "args",
    [
        ["help"],
        ["ls-local", "-l", "folder"],
        ["status", "--short"],
        ["ls-tree", "HEAD", "-l"],
        ["cat-file", "-p", "HEAD"],
        ["log", "--date-order", "--pretty=raw", "--decorate=full", "--max-count=1000", "HEAD", "--"],
        ["diff", "--stat", "--", "dag.py"],
    ],
)
def test_safe_git_commands_are_readonly(args):
    assert is_readonly_git_command(args)


def test_readonly_command_does_not_initialize_repository(tmp_path, monkeypatch):
    from airflow_code_editor import git

    monkeypatch.setattr(git, "get_root_folder", lambda: tmp_path)
    with mock.patch.object(git, "init_git_repo") as init:
        git.execute_git_command(["help"], readonly=True)
    init.assert_not_called()
    assert not (tmp_path / ".git").exists()


def test_readonly_show_does_not_run_textconv(tmp_path, monkeypatch):
    from airflow_code_editor import git

    def run(*args):
        subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True)

    run("init", "-q")
    run("config", "user.name", "Test")
    run("config", "user.email", "test@example.com")
    marker = tmp_path / "textconv-ran"
    run("config", "diff.test.textconv", f"touch {marker}")
    (tmp_path / ".gitattributes").write_text("*.txt diff=test\n")
    (tmp_path / "file.txt").write_text("content\n")
    run("add", ".")
    run("commit", "-qm", "test")
    run("show", "HEAD")
    assert marker.exists()
    marker.unlink()
    monkeypatch.setattr(git, "get_root_folder", lambda: tmp_path)
    monkeypatch.setattr(git, "git_enabled", lambda: True)

    result = git.execute_git_command(["show", "HEAD"], readonly=True)
    assert result.returncode == 0
    assert "content" in result.stdout
    assert not marker.exists()


@pytest.mark.skipif(AIRFLOW_MAJOR_VERSION != 3, reason="FastAPI endpoint is used by Airflow 3")
def test_fastapi_repo_requires_edit_for_unsafe_commands(monkeypatch):
    from fastapi.testclient import TestClient

    from airflow_code_editor.api import fastapi_endpoints

    app = fastapi_endpoints.app
    route = next(route for route in app.routes if getattr(route, "path", None) == "/repo")
    user = object()
    overrides = {dep.call: (lambda: user) for dep in route.dependant.dependencies}
    auth = mock.Mock()
    auth.is_authorized_dag.return_value = False
    execute = mock.Mock(return_value={"ok": True})
    monkeypatch.setattr(fastapi_endpoints, "get_auth_manager", lambda: auth)
    monkeypatch.setattr(fastapi_endpoints.api, "execute_git_command", execute)
    app.dependency_overrides.update(overrides)
    try:
        with TestClient(app) as client:
            for args in (
                ["commit", "--allow-empty", "-m", "message"],
                ["rm-local", "dag.py"],
                ["log", "-1", "--format=content", "--output=dag.py"],
            ):
                assert client.post("/repo", json={"args": args}).status_code == 403
            execute.assert_not_called()
            assert client.post("/repo", json={"args": ["log", "-1"]}).status_code == 200
            execute.assert_called_once_with(["log", "-1"], readonly=True)
            auth.is_authorized_dag.return_value = True
            assert client.post("/repo", json={"args": ["commit", "-m", "message"]}).status_code == 200
            execute.assert_called_with(["commit", "-m", "message"], readonly=False)
    finally:
        for dependency in overrides:
            app.dependency_overrides.pop(dependency, None)


@pytest.mark.skipif(AIRFLOW_MAJOR_VERSION != 3, reason="FastAPI endpoint is used by Airflow 3")
def test_fastapi_git_routes_check_dag_permissions(monkeypatch):
    from airflow.api_fastapi.core_api import security
    from fastapi.testclient import TestClient

    from airflow_code_editor.api import fastapi_endpoints

    app = fastapi_endpoints.app
    user = object()
    auth = mock.Mock()
    auth.is_authorized_dag.side_effect = lambda method, **kwargs: method == "GET"
    execute = mock.Mock(return_value={"ok": True})
    monkeypatch.setattr(security, "get_auth_manager", lambda: auth)
    monkeypatch.setattr(fastapi_endpoints, "get_auth_manager", lambda: auth)
    monkeypatch.setattr(fastapi_endpoints.api, "execute_git_command", execute)
    app.dependency_overrides[security.get_user] = lambda: user
    try:
        with TestClient(app) as client:
            assert client.post("/repo", json={"args": ["log", "-1"]}).status_code == 200
            assert client.post("/repo", json={"args": ["commit", "-m", "message"]}).status_code == 403
            assert client.post("/api/git", json={"args": ["commit", "-m", "message"]}).status_code == 403
            auth.is_authorized_dag.side_effect = lambda method, **kwargs: False
            assert client.post("/repo", json={"args": ["log", "-1"]}).status_code == 403
        execute.assert_called_once_with(["log", "-1"], readonly=True)
    finally:
        app.dependency_overrides.pop(security.get_user, None)


@pytest.mark.skipif(AIRFLOW_MAJOR_VERSION != 2, reason="AppBuilder endpoint is used by Airflow 2")
def test_appbuilder_repo_requires_edit_for_unsafe_commands(monkeypatch):
    from flask import Flask

    from airflow_code_editor import app_builder_view

    auth = mock.Mock()
    auth.is_logged_in.return_value = True
    auth.is_authorized_dag.side_effect = lambda method: method == "GET"
    execute = mock.Mock(return_value="ok")
    monkeypatch.setattr(app_builder_view, "get_auth_manager", lambda: auth)
    monkeypatch.setattr(app_builder_view.api, "execute_git_command", execute)
    app = Flask(__name__)
    view = app_builder_view.appbuilder_code_editor_view
    with app.test_request_context(json={"args": ["log", "--output=dag.py"]}):
        assert view.repo_base().status_code == 403
    execute.assert_not_called()
    with app.test_request_context(json={"args": ["log", "-1"]}):
        assert view.repo_base() == "ok"
    execute.assert_called_once_with(["log", "-1"], readonly=True)
