"""Replace every PNG icon with an SVG wrapping the same bytes, and update the technology references.

The conversion is lossless and does not vectorize: the SVG is no sharper than the source PNG.
"""

import base64
import json
import pathlib
import re
import struct

_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_ICON_FIELD = re.compile(r'("icon"\s*:\s*)("(?:[^"\\]|\\.)*")')


def _wrap(name: str, data: bytes) -> str:
    if len(data) < 24 or not data.startswith(_PNG_SIGNATURE) or data[12:16] != b"IHDR":
        raise ValueError(f"'{name}' is not a PNG image")
    width, height = struct.unpack(">II", data[16:24])
    encoded = base64.b64encode(data).decode("ascii")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">'
        f'<image width="{width}" height="{height}" href="data:image/png;base64,{encoded}"/></svg>\n'
    )


def _free_name(stem: str, taken: set[str]) -> str:
    """Case-insensitive, because CI rejects names that collide on macOS and Windows."""
    name, number = f"{stem}.svg", 1
    while name.lower() in taken:
        suffix = "-png" if number == 1 else f"-png{number}"
        name, number = f"{stem}{suffix}.svg", number + 1
    taken.add(name.lower())
    return name


def convert(src: pathlib.Path) -> int:
    icons = src / "images" / "icons"
    files = sorted(icons.iterdir())
    taken = {file.name.lower() for file in files}
    renames: dict[str, str] = {}
    contents: dict[str, str] = {}
    # build everything before touching the disk, so one broken file changes nothing
    for file in files:
        if file.suffix.lower() == ".png":
            contents[file.name] = _wrap(file.name, file.read_bytes())
            renames[file.name] = _free_name(file.stem, taken)

    for old, new in renames.items():
        (icons / new).write_bytes(contents[old].encode("utf-8"))
        (icons / old).unlink()

    def rename(match: re.Match) -> str:
        icon = json.loads(match[2])
        return (
            match[1] + json.dumps(renames[icon], ensure_ascii=False)
            if icon in renames
            else match[0]
        )

    for path in sorted((src / "technologies").glob("*.json")):
        before = path.read_bytes().decode("utf-8")
        after = _ICON_FIELD.sub(rename, before)
        if after != before:
            path.write_bytes(after.encode("utf-8"))
    return len(renames)


if __name__ == "__main__":
    print(f"converted {convert(pathlib.Path('src'))} PNG icons to SVG")
