import os
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.next_version import bump, parse_tag, plan

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'next_version.py'
MAIN_PUSH = {
    'GITHUB_EVENT_NAME': 'push',
    'GITHUB_REF': 'refs/heads/main',
    'GITHUB_REF_TYPE': 'branch',
    'GITHUB_REF_NAME': 'main',
    'DEFAULT_BRANCH': 'main',
}


@pytest.mark.parametrize(
    ('tag', 'expected'),
    [
        ('v1.2.3', (1, 2, 3)),
        ('v10.0.12', (10, 0, 12)),
        ('1.2.3', None),
        ('v1.2', None),
        ('v1.2.3-rc.1', None),
    ],
)
def test_parse_tag(tag, expected):
    assert parse_tag(tag) == expected


@pytest.mark.parametrize(
    ('subjects', 'expected'),
    [
        (['fix: Tippfehler'], (1, 4, 3)),
        (['Update asyncpg requirement from <1.0.0,>=0.30.0 to >=0.31.0,<1.0.0 (#47)'], (1, 4, 3)),
        (['feature: kein Conventional Commit'], (1, 4, 3)),
        (['feat: Version in /hallo (#57)'], (1, 5, 0)),
        (['fix: a', 'feat(poll): b'], (1, 5, 0)),
        (['refactor!: neues Speicherformat'], (2, 0, 0)),
        (['feat: a', 'fix(storage)!: b'], (2, 0, 0)),
    ],
)
def test_bump(subjects, expected):
    assert bump((1, 4, 2), subjects) == expected


def test_plan_without_tag_starts_at_1_0_0():
    assert plan(None, []) == ((1, 0, 0), True)


def test_plan_without_new_commits_keeps_version():
    assert plan((1, 2, 3), []) == ((1, 2, 3), False)


def test_plan_with_new_commits_bumps():
    assert plan((1, 2, 3), ['feat: x']) == ((1, 3, 0), True)


def git(repo: Path, *args: str) -> None:
    subprocess.run(['git', *args], cwd=repo, check=True, capture_output=True)


def commit(repo: Path, message: str) -> None:
    git(repo, 'commit', '--allow-empty', '-q', '-m', message)


def run_script(repo: Path, **github_env: str) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items() if not key.startswith('GITHUB_')}
    result = subprocess.run(
        [sys.executable, str(SCRIPT)], cwd=repo, env=env | github_env, check=True, capture_output=True, text=True
    )
    return dict(line.split('=', 1) for line in result.stdout.splitlines())


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    git(tmp_path, 'init', '-q', '-b', 'main')
    for key, value in [
        ('user.name', 'Test'),
        ('user.email', 'test@example.com'),
        ('commit.gpgsign', 'false'),
        ('tag.gpgsign', 'false'),
    ]:
        git(tmp_path, 'config', key, value)
    commit(tmp_path, 'chore: initial commit')
    return tmp_path


def test_first_release_is_1_0_0(repo):
    assert run_script(repo, **MAIN_PUSH) == {'version': '1.0.0', 'app_version': '1.0.0', 'release': 'true'}


def test_release_counts_on_from_highest_tag(repo):
    git(repo, 'tag', 'v1.0.9')
    commit(repo, 'fix: a')
    git(repo, 'tag', 'v1.0.10')
    commit(repo, 'feat: Version in /hallo (#57)')
    assert run_script(repo, **MAIN_PUSH) == {'version': '1.1.0', 'app_version': '1.1.0', 'release': 'true'}


def test_rerun_on_tagged_commit_does_not_release_again(repo):
    git(repo, 'tag', 'v1.0.0')
    assert run_script(repo, **MAIN_PUSH) == {'version': '1.0.0', 'app_version': '1.0.0', 'release': 'false'}


def test_pull_request_builds_are_dev_builds(repo):
    git(repo, 'tag', 'v1.0.0')
    commit(repo, 'fix: a')
    output = run_script(
        repo,
        GITHUB_EVENT_NAME='pull_request',
        GITHUB_REF='refs/pull/57/merge',
        GITHUB_REF_TYPE='branch',
        DEFAULT_BRANCH='main',
    )
    assert output == {'version': '1.0.1', 'app_version': '1.0.1-dev', 'release': 'false'}


def test_pushed_tag_sets_the_version(repo):
    git(repo, 'tag', 'v1.0.0')
    commit(repo, 'refactor: a')
    git(repo, 'tag', 'v3.0.0')
    output = run_script(
        repo,
        GITHUB_EVENT_NAME='push',
        GITHUB_REF='refs/tags/v3.0.0',
        GITHUB_REF_TYPE='tag',
        GITHUB_REF_NAME='v3.0.0',
        DEFAULT_BRANCH='main',
    )
    assert output == {'version': '3.0.0', 'app_version': '3.0.0', 'release': 'false'}
