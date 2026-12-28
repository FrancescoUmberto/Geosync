import re
from collections.abc import Iterable, Iterator
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

import requests
from tqdm import tqdm

from ..log import Logger
from ..shared import (
    REQUEST_TIMEOUT,
    atomic_write,
    download_url,
    folder_url,
    state_url,
)
from ..state import PBF, Context, ReplicationState

log = Logger(__name__)

CHUNK_SIZE = 1 << 20  # 1 MiB
HEADER_SIZE = 1 << 16  # 64 KiB: the header is the first block of a PBF, a few bytes


def download_pbf_file(ctx: Context) -> Path:
    """
    Download the PBF file for a given extract from Geofabrik.

    The file is streamed to disk in chunks and renamed into place only when
    complete, so an interrupted download never replaces a good PBF.

    :param ctx: Context of the extract to download.
    :return: Path of the downloaded file.
    :raises requests.RequestException: on network or HTTP errors.
    """
    return download(download_url(ctx.extract), ctx.pbf.path, ctx.extract)


def download(url: str, target: Path, label: str) -> Path:
    """Stream ``url`` to ``target``, which appears only when complete."""
    log.info("Downloading %s to %s", url, target)
    with requests.get(url, stream=True, timeout=REQUEST_TIMEOUT) as response:
        response.raise_for_status()
        size = int(response.headers.get("Content-Length", 0)) or None
        chunks = response.iter_content(chunk_size=CHUNK_SIZE)
        atomic_write(target, _with_progress(chunks, size, label))
    log.info(
        "Downloaded %s (%.1f MiB)", target.name, target.stat().st_size / CHUNK_SIZE
    )
    return target


def dated_extracts(extract: str) -> list[date]:
    """
    The days of the PBFs Geofabrik keeps for ``extract``, oldest first: e.g. the
    first of each year, of the last months, and the last days.

    :raises requests.RequestException: on network or HTTP errors.
    """
    zone = re.escape(extract.split("/")[-1])
    response = requests.get(folder_url(extract), timeout=REQUEST_TIMEOUT)
    response.raise_for_status()
    found = re.findall(rf"(?<![\w-]){zone}-(\d{{6}})\.osm\.pbf", response.text)
    return sorted({datetime.strptime(day, "%y%m%d").date() for day in found})


def remote_position(url: str) -> ReplicationState | None:
    """
    The replication position in the header of a remote PBF: only its first bytes
    are downloaded.

    :return: None if the header has no position.
    :raises requests.RequestException: on network or HTTP errors.
    """
    headers = {"Range": f"bytes=0-{HEADER_SIZE - 1}"}
    with requests.get(
        url, headers=headers, stream=True, timeout=REQUEST_TIMEOUT
    ) as response:
        response.raise_for_status()
        head = next(response.iter_content(chunk_size=HEADER_SIZE), b"")
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "head.osm.pbf"
        path.write_bytes(head)
        return PBF(path).replication_state()


def _with_progress(
    chunks: Iterable[bytes], size: int | None, label: str
) -> Iterator[bytes]:
    """Yield ``chunks`` while drawing a progress bar, only if stderr is a terminal."""
    with tqdm(total=size, desc=label, unit="B", unit_scale=True, disable=None) as bar:
        for chunk in chunks:
            bar.update(len(chunk))
            yield chunk


def fetch_remote_state(ctx: Context) -> ReplicationState:
    """
    Fetch the latest published position of an extract from Geofabrik.

    This is the *remote* state: it is returned, not saved, because it says nothing
    about where the local PBF is.

    :raises requests.RequestException: on network or HTTP errors.
    :raises ValueError: if the response is not a valid state file.
    """
    state_ctx_url = state_url(ctx.extract)
    log.debug("Fetching remote state from %s", state_ctx_url)
    response = requests.get(state_ctx_url, timeout=REQUEST_TIMEOUT)
    response.raise_for_status()
    state = ReplicationState.parse(response.text)
    log.info("Remote state from %s: sequence %d", state_ctx_url, state.sequence)
    return state
