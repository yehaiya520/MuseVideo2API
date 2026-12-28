from pathlib import Path
from tempfile import TemporaryDirectory
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from random_prompt import CAMERA, FRAME, LOOKS, SCENES, random_scene


def test_examples():
    with TemporaryDirectory() as tmp:
        seen, topics, styles = set(), [], []
        for i in range(1000):
            kind = "image" if i % 2 else "video"
            line = random_scene(Path(tmp) / "test.sqlite3", kind)
            topic, = [s[0] for s in SCENES if s[1] in line]
            look, = [s for s in LOOKS if s in line]
            assert topic not in topics[-16:] and look not in styles[-10:]
            assert line not in seen and 30 <= len(line) <= 75, line
            assert any(s in line for s in (FRAME if kind == "image" else CAMERA))
            topics.append(topic)
            styles.append(look)
            seen.add(line)
            if i < 6:
                print(line)
        print(len(seen), len(set(topics)), len(set(styles)), min(map(len,seen)), max(map(len,seen)))


if __name__ == "__main__":
    test_examples()
