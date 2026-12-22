import base64
import json
import pathlib
import struct
import sys
import tempfile
import unittest
from xml.etree import ElementTree

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))

from png_to_svg import convert  # noqa: E402


def png(width: int, height: int) -> bytes:
    return (
        b"\x89PNG\r\n\x1a\n"
        + struct.pack(">I4sII", 13, b"IHDR", width, height)
        + b"rest"
    )


class ConvertTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.src = pathlib.Path(directory.name)
        self.icons = self.src / "images" / "icons"
        self.icons.mkdir(parents=True)
        (self.src / "technologies").mkdir()

    def write_techs(self, text: str) -> pathlib.Path:
        path = self.src / "technologies" / "a.json"
        path.write_bytes(text.encode("utf-8"))
        return path

    def test_replaces_png_with_svg_embedding_the_original_bytes(self):
        data = png(32, 16)
        (self.icons / "A.png").write_bytes(data)
        self.write_techs('{"A": {"icon": "A.png"}}')

        self.assertEqual(convert(self.src), 1)

        self.assertFalse((self.icons / "A.png").exists())
        root = ElementTree.fromstring((self.icons / "A.svg").read_text("utf-8"))
        self.assertEqual(root.get("viewBox"), "0 0 32 16")
        self.assertEqual(
            root[0].get("href"),
            "data:image/png;base64," + base64.b64encode(data).decode(),
        )

    def test_updates_only_icon_references_and_keeps_formatting(self):
        (self.icons / "A.PNG").write_bytes(png(1, 1))
        path = self.write_techs(
            '{\n  "A": {\n    "icon": "A.PNG",\n    "website": "https://a.test/A.PNG"\n  }\n}\n'
        )

        convert(self.src)

        self.assertEqual(
            path.read_bytes().decode("utf-8"),
            '{\n  "A": {\n    "icon": "A.svg",\n    "website": "https://a.test/A.PNG"\n  }\n}\n',
        )

    def test_never_overwrites_an_svg_differing_only_in_case(self):
        (self.icons / "Voog.png").write_bytes(png(1, 1))
        (self.icons / "voog.svg").write_text("<svg/>", "utf-8")
        path = self.write_techs(
            '{"A": {"icon": "Voog.png"}, "B": {"icon": "voog.svg"}}'
        )

        convert(self.src)

        self.assertEqual((self.icons / "voog.svg").read_text("utf-8"), "<svg/>")
        self.assertTrue((self.icons / "Voog-png.svg").exists())
        techs = json.loads(path.read_text("utf-8"))
        self.assertEqual(
            [techs["A"]["icon"], techs["B"]["icon"]], ["Voog-png.svg", "voog.svg"]
        )

    def test_rejects_a_file_that_is_not_a_png_and_changes_nothing(self):
        (self.icons / "A.png").write_bytes(png(1, 1))
        (self.icons / "B.png").write_bytes(b"GIF89a" + bytes(30))

        with self.assertRaises(ValueError):
            convert(self.src)

        self.assertEqual(
            sorted(p.name for p in self.icons.iterdir()), ["A.png", "B.png"]
        )

    def test_second_run_is_a_no_op(self):
        (self.icons / "A.png").write_bytes(png(1, 1))
        self.write_techs('{"A": {"icon": "A.png"}}')
        convert(self.src)

        self.assertEqual(convert(self.src), 0)


if __name__ == "__main__":
    unittest.main()
