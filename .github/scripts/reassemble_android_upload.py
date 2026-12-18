import json
from pathlib import Path

upload_folder = Path("foxwin_android_upload")
manifest_path = upload_folder / "manifest.json"
if not manifest_path.is_file():
    raise SystemExit("FoxWin upload manifest is missing.")

manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
chunk_count = int(manifest.get("chunk_count", 0))
if chunk_count < 1:
    raise SystemExit("FoxWin upload manifest contains no archive parts.")

archive_path = Path("sonic4-1_android.zip")
with archive_path.open("wb") as output:
    for index in range(chunk_count):
        part_path = upload_folder / f"part-{index:04d}.bin"
        if not part_path.is_file():
            raise SystemExit(f"Missing FoxWin upload part: {part_path}")
        with part_path.open("rb") as part:
            while True:
                block = part.read(1024 * 1024)
                if not block:
                    break
                output.write(block)

expected_size = int(manifest.get("archive_bytes", -1))
if expected_size >= 0 and archive_path.stat().st_size != expected_size:
    raise SystemExit("Reassembled Android project archive size does not match the manifest.")
print(f"Reassembled {chunk_count} project parts into {archive_path}.")
