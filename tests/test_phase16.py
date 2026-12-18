"""Recovery guardrails using only temporary synthetic files."""

from pathlib import Path

import pytest
from cryptography.fernet import Fernet, InvalidToken
from infrastructure import recovery


def test_retention(tmp_path: Path) -> None:
    for date in ("20260101", "20260102", "20260201", "20260301", "20260302"):
        (tmp_path / f"snapshot-{date}T000000.enc").touch()
    unrelated = tmp_path / "other.enc"
    unrelated.touch()
    recovery.prune(tmp_path, [1, 1, 3])
    assert unrelated.exists()
    assert sorted(p.name[9:17] for p in tmp_path.glob("snapshot-*")) == [
        "20260102",
        "20260201",
        "20260302",
    ]


def test_authenticated_backup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BACKUP_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("COMPOSE_PROJECT_NAME", "ops-demo")
    monkeypatch.setattr(recovery, "pg", lambda *args, **kwargs: b"private-value")
    monkeypatch.setattr(recovery, "objects", lambda *args: bytes(10240))
    recovery.main("backup", tmp_path)
    path = next(tmp_path.glob("*.enc"))
    assert b"private-value" not in path.read_bytes()
    with pytest.raises(ValueError, match="restore into"):
        recovery.main("restore", path)
    path.write_bytes(path.read_bytes()[5:])
    with pytest.raises(InvalidToken):
        recovery.main("verify", path)
