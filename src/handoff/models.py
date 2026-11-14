"""Versioned pack schema. Unknown fields and broken evidence links are rejected."""

from datetime import UTC, datetime
from pathlib import PurePosixPath
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def now() -> str:
    return datetime.now(UTC).isoformat()


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class FileState(Model):
    path: str
    sha256: str | None = None
    state: Literal["present", "deleted", "symlink", "unreadable", "unstable"] = "present"
    mode: int | None = None

    @field_validator("path")
    @classmethod
    def relative_path(cls, value: str) -> str:
        path = PurePosixPath(value)
        if path.is_absolute() or ".." in path.parts or not value or "\\" in value:
            raise ValueError("file references must use relative repository paths")
        return value


class Snapshot(Model):
    head: str | None
    branch: str
    roots: list[str] = Field(default_factory=list)
    files: list[FileState] = Field(default_factory=list)
    status: str = ""
    diff: str = ""
    diff_truncated: bool = False
    captured_at: str = Field(default_factory=now)
    shallow: bool = False


class Evidence(Model):
    id: str
    kind: Literal["file", "diff", "command", "user"]
    summary: str
    paths: list[str] = Field(default_factory=list)
    command: list[str] = Field(default_factory=list)
    exit_code: int | None = None
    output: str = ""
    observed_at: str = Field(default_factory=now)
    repository_digest: str | None = None
    workspace_changed: bool = False


class Decision(Model):
    choice: str = Field(min_length=1)
    reason: str = Field(min_length=1)
    alternatives: list[str] = Field(default_factory=list)


class CodeReference(Model):
    path: str
    symbol: str = ""
    commit: str | None = None

    @field_validator("path")
    @classmethod
    def safe_path(cls, value: str) -> str:
        return FileState(path=value).path


class SessionInput(Model):
    completed: list[str] = Field(default_factory=list)
    observations: list[str] = Field(default_factory=list)
    decisions: list[Decision] = Field(default_factory=list)
    pending: list[str] = Field(default_factory=list)
    references: list[str] = Field(default_factory=list)
    transcript: str = Field(default="", max_length=100_000)
    code_references: list[CodeReference] = Field(default_factory=list)

    @field_validator("references")
    @classmethod
    def safe_references(cls, values: list[str]) -> list[str]:
        return [FileState(path=value).path for value in values]


class Claim(Model):
    text: str = Field(min_length=1)
    status: Literal["completed", "partial", "failure", "pending", "decision"]
    confidence: Literal["verified", "inferred", "user-provided"] = "user-provided"
    evidence_ids: list[str] = Field(default_factory=list)
    reason: str = ""


class Briefing(Model):
    summary: str
    claims: list[Claim] = Field(default_factory=list)
    next_steps: list[str] = Field(default_factory=list)
    source: Literal["local", "ai"] = "local"


class RefreshInfo(Model):
    previous_head: str | None
    changed_paths: list[str] = Field(default_factory=list)


class Pack(Model):
    schema_version: Literal[1] = 1
    id: str = Field(default_factory=lambda: str(uuid4()))
    goal: str = Field(min_length=1)
    acceptance: list[str] = Field(default_factory=list)
    created_at: str = Field(default_factory=now)
    parent_id: str | None = None
    snapshot: Snapshot
    evidence: list[Evidence] = Field(default_factory=list)
    briefing: Briefing | None = None
    review: Literal["draft", "approved", "rejected"] = "draft"
    reviewed_at: str | None = None
    session: SessionInput | None = None
    delta: RefreshInfo | None = None

    @field_validator("id", "parent_id")
    @classmethod
    def canonical_id(cls, value: str | None) -> str | None:
        return str(UUID(value)) if value is not None else None

    @model_validator(mode="after")
    def check_links(self) -> "Pack":
        file_paths = [file.path for file in self.snapshot.files]
        if len(file_paths) != len(set(file_paths)):
            raise ValueError("duplicate snapshot paths")
        ids = [item.id for item in self.evidence]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate evidence IDs")
        if self.session and not any(
            e.id == "session-input" and e.kind == "user" for e in self.evidence
        ):
            raise ValueError("session notes require their original input evidence")
        if self.briefing:
            for claim in self.briefing.claims:
                if not set(claim.evidence_ids).issubset(ids):
                    raise ValueError("claim references unknown evidence")
                if claim.confidence == "verified" and not claim.evidence_ids:
                    raise ValueError("verified claims require evidence")
                if claim.confidence == "verified":
                    linked = [e for e in self.evidence if e.id in claim.evidence_ids]
                    if all(e.kind == "user" for e in linked):
                        raise ValueError("user statements alone cannot verify a claim")
        return self
