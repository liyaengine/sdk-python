"""Documents in runs.

Attach files to an agent run (`agents.run`), an intent run (`intents.run`) or a workflow run, and read back what the run made of them.
Mirrors the API's `input["attachments"]` and the `attachments` provenance in the response.

The agent must accept documents (`behavior_config.documents.accept`) and an intent's prompt must use `{{attachments_text}}`; a run that
attaches files to one that does not is refused with `DOCUMENTS_NOT_ACCEPTED`. Nothing is stored unless the agent sets
`behavior_config.documents.keep_days`.
"""
from __future__ import annotations

import base64
import os
from dataclasses import dataclass
from typing import Any, Dict, List, Literal, Optional, TypedDict, Union


class RunAttachment(TypedDict):
    """A file for a run, sent in `input["attachments"]`. PDF, DOCX, XLSX, CSV, PPTX, text, or an image or scan. Up to 10 files, 15 MB each."""

    file_name: str
    #: The file's bytes as base64 (a data: URL is accepted).
    file_base64: str


class DocumentDisagreement(TypedDict):
    """Two readings of a scanned page's figures that differ. Check the original."""

    #: The PDF page, or None when the reads carried no page markers.
    page: Optional[int]
    #: Figures the first reading shows that the second does not.
    first_read: List[str]
    #: Figures the second reading, by a different model, shows that the first does not.
    second_read: List[str]


class DocumentProvenance(TypedDict, total=False):
    """What a run made of one attached file. No file bytes and no document text.

    For an agent run it is `result["attachments"]`; for an intent run it is `response["metadata"]["attachments"]`.
    """

    file_name: str
    format: str
    pages: int
    #: Pages read by AI from an image or scan. Digits and dates on these pages can be misread.
    ai_read_pages: List[int]
    warnings: List[str]
    #: 'checked': a different model read the figures and they were compared. 'unavailable': none could be used. 'failed': the check errored.
    second_read: Literal["checked", "unavailable", "failed"]
    disagreements: List[DocumentDisagreement]
    #: Set when the agent keeps originals (keep_days): the kept copy, and when it is deleted.
    document_id: str
    retained_until: str
    #: 'failed' when the agent keeps originals but this one could not be stored. The run itself was not affected.
    retention: Literal["failed"]


class AgentDocumentsConfig(TypedDict, total=False):
    """An agent's settings for documents (`behavior_config["documents"]`). Off unless `accept` is True."""

    accept: bool
    #: File extensions the agent takes, for example ["pdf", "png"]. Leave out for every supported type.
    allowed_types: List[str]
    #: The most files one run may attach (1 to 10).
    max_files: int
    #: Keep the original of each file a run read for this many days (1 to 365), encrypted with the workspace key. Leave out to read and discard.
    keep_days: int


@dataclass(frozen=True)
class KeptDocument:
    """A document kept for a run. No content: download it with `agents.download_run_document`."""

    id: str
    file_name: str
    size_bytes: int
    ai_read_pages: List[int]
    created_at: str
    expires_at: str
    mime_type: Optional[str] = None
    pages: Optional[int] = None
    provenance: Optional[Dict[str, Any]] = None

    @classmethod
    def _from_dict(cls, data: Dict[str, Any]) -> "KeptDocument":
        return cls(
            id=data["id"], file_name=data["file_name"], size_bytes=data["size_bytes"],
            ai_read_pages=data.get("ai_read_pages") or [], created_at=data["created_at"], expires_at=data["expires_at"],
            mime_type=data.get("mime_type"), pages=data.get("pages"), provenance=data.get("provenance"),
        )


@dataclass(frozen=True)
class DownloadedDocument:
    """A downloaded document."""

    file_name: str
    content_type: str
    data: bytes


def attachment_from_bytes(file_name: str, data: Union[bytes, bytearray, memoryview]) -> RunAttachment:
    """Makes an attachment from a file's bytes."""
    return {"file_name": file_name, "file_base64": base64.b64encode(bytes(data)).decode("ascii")}


def attachment_from_path(path: Union[str, "os.PathLike[str]"], file_name: Optional[str] = None) -> RunAttachment:
    """Reads a file from disk into an attachment. `file_name` defaults to the file's own name, whose extension decides how it is read."""
    with open(path, "rb") as fh:
        return attachment_from_bytes(file_name or os.path.basename(os.fspath(path)), fh.read())
