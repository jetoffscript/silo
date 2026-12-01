import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from experiments.export_photo_demo import export


class StaticPhotoRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "replay.js"
            export(path)
            cls.pages = json.loads(path.read_text().removeprefix("const photoReplay = ").removesuffix(";\n"))

    def choose(self, key, label):
        return next(target for target, name in self.pages[key]["actions"] if name == label)

    def test_all_pages_and_targets_are_reachable(self):
        visited = set()
        queue = ["start"]
        while queue:
            key = queue.pop()
            if key not in visited:
                visited.add(key)
                queue.extend(target for target, _ in self.pages[key]["actions"])
        self.assertEqual(visited, set(self.pages))

    def test_player_can_return_to_the_same_letter_after_acting(self):
        first = self.choose("archive-post-filed", "一步")
        notice = self.choose(first, "在下层张贴“请留意回执缺了拍摄年月”")
        self.assertEqual(self.choose(notice, "回到张贴前"), first)
        read = self.choose(notice, "一步")
        self.assertEqual(self.pages[read]["time"], "10:45")
        bai = self.choose(read, "一步")
        copy = self.choose(bai, "寄回执副本给柏宁")
        self.assertEqual(self.choose(copy, "回到投信前"), bai)
        response = self.choose(copy, "一步")
        self.assertEqual(self.pages[response]["time"], "16:45")
        after = self.choose(copy, "到交班")
        without = self.choose(bai, "到交班")
        self.assertEqual(self.choose(response, "一步"), after)
        self.assertFalse(any("副本收到了" in row["text"] for row in self.pages[without]["letters"]))
        self.assertTrue(any("副本收到了" in row["text"] for row in self.pages[after]["letters"]))
