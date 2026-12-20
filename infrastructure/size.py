"""Compare cumulative layer payloads, including overwritten files."""

import subprocess
import sys
import tarfile
import zlib

for tag in sys.argv[1:]:
    raw = packed = 0
    with subprocess.Popen(["docker", "save", tag], stdout=subprocess.PIPE) as process:
        with tarfile.open(fileobj=process.stdout, mode="r|") as archive:
            for member in archive:
                if not member.isfile() or not member.name.startswith("blobs/"):
                    continue
                source = archive.extractfile(member)
                header = source.read(2)
                if header != b"\x1f\x8b":
                    continue
                stream = zlib.decompressobj(31)
                packed += member.size
                stream.decompress(header)
                while block := source.read(65536):
                    raw += len(stream.decompress(block))
                if not stream.eof:
                    raise ValueError("truncated gzip layer")
        if process.wait() or not raw:
            raise ValueError("requires Docker OCI gzip layers")
    print(tag, "gzip bytes", packed, "raw bytes", raw)
