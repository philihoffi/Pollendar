from datetime import UTC, datetime

from src.utils.version import BuildInfo, read_build_info


def test_release_build():
    info = read_build_info(
        {
            'POLLENDAR_VERSION': '1.4.2',
            'POLLENDAR_COMMIT': 'c9836b4e1d2f3a4b5c6d7e8f9a0b1c2d3e4f5a6b',
            'POLLENDAR_BUILD_DATE': '2026-12-07T20:37:30.594Z',
        }
    )
    assert info.describe() == 'Pollendar v1.4.2\nCommit c9836b4'


def test_build_date_is_read_as_utc():
    info = read_build_info({'POLLENDAR_VERSION': '1.0.0', 'POLLENDAR_BUILD_DATE': '2026-12-07T23:30:00Z'})
    assert info.built_at == datetime(2026, 12, 7, 23, 30, tzinfo=UTC)


def test_local_run_without_build_info():
    assert read_build_info({}).describe() == 'Pollendar dev'


def test_local_docker_build_with_dockerfile_defaults():
    info = read_build_info({'POLLENDAR_VERSION': 'dev', 'POLLENDAR_COMMIT': '', 'POLLENDAR_BUILD_DATE': ''})
    assert info == BuildInfo('dev')
    assert info.describe() == 'Pollendar dev'


def test_pull_request_build_with_invalid_date():
    info = read_build_info({'POLLENDAR_VERSION': '1.0.1-dev', 'POLLENDAR_BUILD_DATE': 'kaputt'})
    assert info.built_at is None
    assert info.describe() == 'Pollendar v1.0.1-dev'


def test_single_line_for_the_log():
    info = BuildInfo('1.0.0', 'abcdef1234', datetime(2026, 12, 7, 12, tzinfo=UTC))
    assert info.describe(' · ') == 'Pollendar v1.0.0 · Commit abcdef1'
