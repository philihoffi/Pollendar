"""Determine the version number of a CI build.

Every push to the default branch becomes a release, starting at 1.0.0. The commit
titles since the last v* tag decide the bump (Conventional Commits): `type!:`
bumps major, `feat:` bumps minor, anything else bumps patch.

Prints GitHub Actions outputs:
    version=1.4.2      SemVer of this build
    app_version=1.4.2  shown by /hallo; other branches and PRs get a -dev suffix
    release=true       whether CI should tag the commit as v<version>
"""

import os
import re
import subprocess
import sys

Version = tuple[int, int, int]

START_VERSION: Version = (1, 0, 0)
TAG_RE = re.compile(r'v(\d+)\.(\d+)\.(\d+)')
BREAKING_RE = re.compile(r'\w+(\([^)]*\))?!:')
FEATURE_RE = re.compile(r'feat(\([^)]*\))?:', re.IGNORECASE)


def parse_tag(tag: str) -> Version | None:
    match = TAG_RE.fullmatch(tag.strip())
    return (int(match[1]), int(match[2]), int(match[3])) if match else None


def bump(current: Version, subjects: list[str]) -> Version:
    major, minor, patch = current
    if any(BREAKING_RE.match(subject) for subject in subjects):
        return major + 1, 0, 0
    if any(FEATURE_RE.match(subject) for subject in subjects):
        return major, minor + 1, 0
    return major, minor, patch + 1


def plan(latest: Version | None, subjects: list[str]) -> tuple[Version, bool]:
    """Return the version of HEAD and whether it is new, i.e. still needs a tag."""
    if latest is None:
        return START_VERSION, True
    if not subjects:
        return latest, False
    return bump(latest, subjects), True


def git(*args: str) -> str:
    result = subprocess.run(
        ['git', *args], check=True, capture_output=True, text=True, encoding='utf-8', errors='replace'
    )
    return result.stdout


def main() -> None:
    env = os.environ
    default_ref = f"refs/heads/{env.get('DEFAULT_BRANCH') or 'main'}"
    on_default_branch = env.get('GITHUB_EVENT_NAME') == 'push' and env.get('GITHUB_REF') == default_ref
    pushed_tag = parse_tag(env.get('GITHUB_REF_NAME', '')) if env.get('GITHUB_REF_TYPE') == 'tag' else None

    if pushed_tag:
        version, release, final = pushed_tag, False, True
        reason = f"pushed tag {env['GITHUB_REF_NAME']}"
    else:
        tags: dict[Version, str] = {}
        for name in git('tag', '--list', 'v*', '--merged', 'HEAD').split():
            if parsed := parse_tag(name):
                tags[parsed] = name
        latest = max(tags, default=None)
        subjects = git('log', '--format=%s', f'{tags[latest]}..HEAD').splitlines() if latest else []
        version, is_new = plan(latest, subjects)
        release, final = is_new and on_default_branch, on_default_branch
        reason = f"last tag {tags[latest] if latest else 'none'}, {len(subjects)} new commit(s)"

    text = '.'.join(map(str, version))
    print(f'version={text}')
    print(f"app_version={text if final else text + '-dev'}")
    print(f'release={str(release).lower()}')
    print(f'Version {text} ({reason}), release: {release}', file=sys.stderr)


if __name__ == '__main__':
    main()
