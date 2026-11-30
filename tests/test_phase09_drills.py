"""Failure drills for the Phase 09 report. Assertions are the observed behavior."""

from pathlib import Path

from ml.tracking.checksum import ArtifactChecksumError, require_checksum
from pipelines.store import PipelineStore

from app.core.config import Settings
from app.core.health import readiness


def test_database_down_readiness_does_not_echo_the_password() -> None:
    result = readiness(
        Settings(database_url="postgresql://retailops:drill-secret@127.0.0.1:1/retailops")
    )
    assert result.ready is False
    assert result.checks == {"database": "unreachable"}
    assert "drill-secret" not in str(result.checks)


def test_artifact_checksum_mismatch_raises(tmp_path: Path) -> None:
    artifact = tmp_path / "model.txt"
    artifact.write_text("weights", encoding="utf-8")
    try:
        require_checksum(tmp_path, "0" * 64)
    except ArtifactChecksumError as exc:
        message = str(exc)
    else:
        raise AssertionError("checksum mismatch was accepted")
    assert "expected" in message
    assert message != "0" * 64


def test_duplicate_pipeline_key_returns_the_original_row(tmp_path: Path) -> None:
    store = PipelineStore(tmp_path / "runs.sqlite")
    try:
        first, created = store.begin("train", "same-key", 1, single_flight=False)
        second, again = store.begin("train", "same-key", 2, single_flight=False)
    finally:
        store.close()
    assert created is True
    assert again is False
    assert second.id == first.id
    assert second.status == "running"
