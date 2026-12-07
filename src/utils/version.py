"""Version of the running build, baked into the Docker image by CI (see Dockerfile)."""

import os
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime

from src.utils.helpers import TZ


@dataclass(frozen=True)
class BuildInfo:
    version: str
    commit: str | None = None
    built_at: datetime | None = None

    @property
    def label(self) -> str:
        """'v1.4.2' for numbered builds, otherwise the raw value such as 'dev'."""
        return f'v{self.version}' if self.version[:1].isdigit() else self.version

    @property
    def details(self) -> str:
        parts = []
        if self.commit:
            parts.append(f'Commit {self.commit[:7]}')
        if self.built_at:
            parts.append(f'gebaut {self.built_at.astimezone(TZ):%d.%m.%Y}')
        return ' · '.join(parts)

    def describe(self, separator: str = '\n') -> str:
        """'Pollendar v1.4.2', followed by commit and build date if known."""
        head = f'Pollendar {self.label}'
        return f'{head}{separator}{self.details}' if self.details else head


def read_build_info(env: Mapping[str, str] = os.environ) -> BuildInfo:
    return BuildInfo(
        version=env.get('POLLENDAR_VERSION', '').strip() or 'dev',
        commit=env.get('POLLENDAR_COMMIT', '').strip() or None,
        built_at=_parse_timestamp(env.get('POLLENDAR_BUILD_DATE', '')),
    )


def _parse_timestamp(raw: str) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(raw.strip())
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
