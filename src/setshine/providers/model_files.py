"""Local model files Setshine knows how to fetch and verify.

Each entry has a fixed URL, size and SHA-256, so the UI can state the download
size before asking, and a tampered or truncated file is rejected. Ollama models
are managed by Ollama itself and are not listed here.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from pathlib import Path

import httpx

from setshine.core.errors import SetshineError

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class ModelFile:
    id: str
    kind: str  # "whisper" | "kokoro" | "vad"
    filename: str
    url: str
    size_bytes: int
    sha256: str
    label: str
    note: str = ""
    license: str = ""


_HF_WHISPER = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/"
_KOKORO = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"

CATALOG: tuple[ModelFile, ...] = (
    ModelFile(
        "whisper-large-v3-turbo-q5_0",
        "whisper",
        "ggml-large-v3-turbo-q5_0.bin",
        _HF_WHISPER + "ggml-large-v3-turbo-q5_0.bin",
        574_041_195,
        "394221709cd5ad1f40c46e6031ca61bce88931e6e088c188294c6d5a55ffa7e2",
        "Whisper large-v3-turbo (multilingual)",
        "Best accuracy, including Hindi and Hinglish.",
        "MIT",
    ),
    ModelFile(
        "whisper-small",
        "whisper",
        "ggml-small.bin",
        _HF_WHISPER + "ggml-small.bin",
        487_601_967,
        "1be3a9b2063867b937e64e2ec7483364a79917e157fa98c5d94b5c1fffea987b",
        "Whisper small (multilingual)",
        "Faster, less accurate for Hindi.",
        "MIT",
    ),
    ModelFile(
        "whisper-base-en",
        "whisper",
        "ggml-base.en.bin",
        _HF_WHISPER + "ggml-base.en.bin",
        147_964_211,
        "a03779c86df3323075f5e796cb2ce5029f00ec8869eee3fdfb897afe36c6d002",
        "Whisper base (English only)",
        "Fastest, English only.",
        "MIT",
    ),
    ModelFile(
        "kokoro-v1.0",
        "kokoro",
        "kokoro-v1.0.onnx",
        _KOKORO + "kokoro-v1.0.onnx",
        325_532_387,
        "7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5",
        "Kokoro 82M voice model",
        "Natural local voices in English, Hindi and more.",
        "Apache-2.0",
    ),
    ModelFile(
        "kokoro-voices-v1.0",
        "kokoro",
        "voices-v1.0.bin",
        _KOKORO + "voices-v1.0.bin",
        28_214_398,
        "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d",
        "Kokoro voice pack (54 voices)",
        license="Apache-2.0",
    ),
    ModelFile(
        "silero-vad-v5",
        "vad",
        "silero_vad.onnx",
        "https://raw.githubusercontent.com/snakers4/silero-vad/v5.1.2/src/silero_vad/data/silero_vad.onnx",
        2_327_524,
        "2623a2953f6ff3d2c1e61740c6cdb7168133479b267dfef114a4a3cc5bdd788f",
        "Silero voice activity detector",
        license="MIT",
    ),
)

BY_ID = {m.id: m for m in CATALOG}
BY_FILENAME = {m.filename: m for m in CATALOG}


class ModelFiles:
    def __init__(self, models_dir: Path) -> None:
        self.models_dir = models_dir

    def path(self, entry: ModelFile) -> Path:
        return self.models_dir / entry.kind / entry.filename

    def path_for(self, kind: str, filename: str) -> Path:
        # Filenames come from settings; refuse anything that could escape the models dir.
        if "/" in filename or filename.startswith(".") or "\\" in filename:
            raise SetshineError("That model file name isn't valid.", code="invalid_model_file")
        return self.models_dir / kind / filename

    def installed(self, entry: ModelFile) -> bool:
        path = self.path(entry)
        return path.exists() and path.stat().st_size == entry.size_bytes

    def status(self) -> list[dict[str, object]]:
        return [
            {
                "id": m.id,
                "kind": m.kind,
                "label": m.label,
                "note": m.note,
                "sizeBytes": m.size_bytes,
                "installed": self.installed(m),
                "license": m.license,
            }
            for m in CATALOG
        ]

    async def verify(self, entry: ModelFile) -> bool:
        path = self.path(entry)
        if not path.exists():
            return False
        return await asyncio.to_thread(_sha256, path) == entry.sha256

    async def download(
        self,
        entry: ModelFile,
        *,
        approved_size: int,
        transport: httpx.AsyncBaseTransport | None = None,
        on_progress: Callable[[int, int], None] | None = None,
    ) -> AsyncIterator[int]:
        """Download ``entry`` after the user approved ``approved_size`` bytes.

        Writes to a ``.part`` file, verifies size and SHA-256, then renames.
        Yields bytes downloaded so far.
        """
        if approved_size != entry.size_bytes:
            raise SetshineError(
                "Setshine didn't download the model.",
                reason="The approved size doesn't match the file.",
                code="download_not_approved",
            )
        target = self.path(entry)
        target.parent.mkdir(parents=True, exist_ok=True)
        part = target.with_suffix(target.suffix + ".part")
        digest = hashlib.sha256()
        done = 0
        async with (
            httpx.AsyncClient(
                follow_redirects=True, timeout=httpx.Timeout(30.0, read=60.0), transport=transport
            ) as client,
            client.stream("GET", entry.url) as resp,
        ):
            if resp.status_code != 200:
                raise SetshineError(
                    f"{entry.label} couldn't be downloaded.",
                    reason=f"The server answered {resp.status_code}.",
                    action="Check your internet connection and try again.",
                    code="download_failed",
                    retryable=True,
                )
            with part.open("wb") as fh:
                async for block in resp.aiter_bytes(1 << 20):
                    done += len(block)
                    if done > entry.size_bytes:
                        break
                    digest.update(block)
                    fh.write(block)
                    if on_progress:
                        on_progress(done, entry.size_bytes)
                    yield done
        if done != entry.size_bytes or digest.hexdigest() != entry.sha256:
            part.unlink(missing_ok=True)
            raise SetshineError(
                f"{entry.label} didn't pass verification.",
                reason="The downloaded file doesn't match the expected checksum.",
                action="Try the download again.",
                code="download_corrupt",
                retryable=True,
            )
        part.replace(target)
        log.info("installed model file %s", entry.id)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()
