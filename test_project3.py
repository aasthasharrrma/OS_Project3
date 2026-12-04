import random
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path


PROJECT = Path(__file__).resolve().parent
MAX = (1 << 64) - 1


def header(root, next_block):
    return struct.pack(">8sQQ488x", b"4348PRJ3", root, next_block)


def node(block, parent, pairs, children=()):
    keys = [key for key, value in pairs]
    values = [value for key, value in pairs]
    fields = [block, parent, len(pairs)]
    fields += keys + [0] * (19 - len(keys))
    fields += values + [0] * (19 - len(values))
    fields += list(children) + [0] * (20 - len(children))
    return struct.pack(">61Q24x", *fields)


def fixture():
    pairs = [(i, i * 7) for i in range(37)]
    return (header(3, 5) + node(1, 3, pairs[:12]) + node(2, 3, pairs[13:25])
            + node(3, 0, [pairs[12], pairs[25]], [1, 2, 4]) + node(4, 3, pairs[26:]))


class ProjectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run(["javac", "--release", "11", "-Xlint:all", "-Werror", "Project3.java"],
                       cwd=PROJECT, check=True)

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.index = self.directory / "tree.idx"

    def cli(self, *args, success=True):
        result = subprocess.run([str(PROJECT / "project3"), *map(str, args)], cwd=self.directory,
                                capture_output=True, text=True, timeout=30)
        if success:
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stderr, "")
        else:
            self.assertNotEqual(result.returncode, 0, args)
            self.assertTrue(result.stderr.strip(), args)
            self.assertNotIn("Exception in thread", result.stderr)
        return result.stdout

    def check_tree(self, expected):
        data = self.index.read_bytes()
        magic, root, next_block = struct.unpack_from(">8sQQ", data)
        self.assertEqual(magic, b"4348PRJ3")
        self.assertEqual(len(data), 512 * next_block)
        visited = set()
        depths = set()
        pairs = []

        def visit(block, parent, depth):
            self.assertTrue(0 < block < next_block)
            self.assertNotIn(block, visited)
            visited.add(block)
            own, actual_parent, count, *fields = struct.unpack_from(">61Q", data, 512 * block)
            self.assertEqual((own, actual_parent), (block, parent))
            self.assertTrue((9 if parent else 1) <= count <= 19)
            children = fields[38:38 + count + 1]
            if children[0] == 0:
                self.assertEqual(children, [0] * len(children))
                depths.add(depth)
            else:
                self.assertTrue(all(children))
            for i in range(count + 1):
                if children[i]:
                    visit(children[i], block, depth + 1)
                if i < count:
                    pairs.append((fields[i], fields[19 + i]))

        if root:
            visit(root, 0, 1)
        self.assertEqual(visited, set(range(1, next_block)))
        self.assertEqual(pairs, sorted(expected.items()))
        self.assertLessEqual(len(depths), 1)
        return depths.pop() if depths else 0

    def test_empty_index_and_exclusive_create(self):
        self.cli("create", self.index)
        self.assertEqual(self.index.read_bytes(), header(0, 1))
        self.cli("create", self.index, success=False)
        self.assertEqual(self.index.read_bytes(), header(0, 1))
        self.cli("search", self.index, 0, success=False)
        self.assertEqual(self.cli("print", self.index), "")
        self.cli("extract", self.index, "empty.csv")
        self.assertEqual((self.directory / "empty.csv").read_bytes(), b"")

    def test_unsigned_boundaries_and_duplicate_policy(self):
        self.cli("create", self.index)
        expected = {MAX: 0, 0: MAX, 1 << 63: 42, (1 << 63) - 1: 9}
        for key, value in expected.items():
            self.cli("insert", self.index, key, value)
            self.assertEqual(self.cli("search", self.index, key), f"{key},{value}\n")
        before = self.index.read_bytes()
        self.cli("insert", self.index, MAX, 13, success=False)
        self.assertEqual(self.index.read_bytes(), before)
        self.check_tree(expected)

    def test_read_and_extend_independent_index(self):
        self.index.write_bytes(fixture())
        expected = {i: i * 7 for i in range(37)}
        for key in (0, 12, 19, 25, 36):
            self.assertEqual(self.cli("search", self.index, key), f"{key},{7 * key}\n")
        self.cli("insert", self.index, 40, MAX)
        expected[40] = MAX
        self.check_tree(expected)

    def test_splits_and_csv_roundtrip(self):
        for order in ("ascending", "descending", "shuffled"):
            with self.subTest(order=order):
                keys = list(range(7000))
                rng = random.Random(4348)
                if order == "descending":
                    keys.reverse()
                if order == "shuffled":
                    rng.shuffle(keys)
                expected = {key: rng.getrandbits(64) for key in keys}
                source = self.directory / "input.csv"
                source.write_text("".join(f"{k},{v}\n" for k, v in expected.items()))
                self.cli("create", self.index)
                self.cli("load", self.index, source)
                self.assertGreaterEqual(self.check_tree(expected), 3)
                for key in [0, 9, 10, 1001, 6999]:
                    self.assertEqual(self.cli("search", self.index, key), f"{key},{expected[key]}\n")
                self.cli("search", self.index, MAX, success=False)
                csv = self.directory / "output.csv"
                sorted_text = "".join(f"{k},{v}\n" for k, v in sorted(expected.items()))
                self.assertEqual(self.cli("print", self.index), sorted_text)
                self.cli("extract", self.index, csv)
                self.assertEqual(csv.read_text(), sorted_text)
                csv.write_text("keep this output\n")
                self.cli("extract", self.index, csv, success=False)
                self.assertEqual(csv.read_text(), "keep this output\n")
                csv.unlink()
                self.cli("extract", self.index, csv)
                self.index.unlink()
                self.cli("create", self.index)
                self.cli("load", self.index, csv)
                self.check_tree(expected)
                self.index.unlink()
                csv.unlink()

    def test_rejected_arguments(self):
        self.cli("create", self.index)
        before = self.index.read_bytes()
        for args in [(), ("PRINT", self.index), ("create",), ("print", self.index, "extra"),
                     ("insert", self.index, "1"), ("load", self.index), ("extract", self.index)]:
            self.cli(*args, success=False)
        for bad in ("", "-1", "1.5", "1e3", "x", str(MAX + 1)):
            self.cli("insert", self.index, bad, 0, success=False)
            self.cli("insert", self.index, 0, bad, success=False)
            self.cli("search", self.index, bad, success=False)
        self.cli("load", self.index, "missing.csv", success=False)
        for args in [("insert", 1, 2), ("load", "missing.csv"), ("print",),
                     ("search", 1), ("extract", "out.csv")]:
            self.cli(args[0], "missing.idx", *args[1:], success=False)
        self.assertFalse((self.directory / "missing.idx").exists())
        self.assertFalse((self.directory / "out.csv").exists())
        self.assertEqual(self.index.read_bytes(), before)

    def test_load_errors_and_prefix_persistence(self):
        self.cli("create", self.index)
        csv = self.directory / "rows.csv"
        csv.write_bytes(b" 3 , 7 \r\n1,0\r\nwrong\r\n8,9")
        self.cli("load", self.index, csv, success=False)
        for row in ("1,2", "2,3,4", ",6", "2,", "", "7,-1"):
            csv.write_text(row + "\n")
            self.cli("load", self.index, csv, success=False)
        self.check_tree({1: 0, 3: 7})

    def test_invalid_indexes(self):
        original = fixture()
        cases = [b"", original[:-1], b"badmagic" + original[8:], original + bytes(512)]
        for offset, value in [(8, 8), (16, 1), (512, 0), (520, 2), (528, 20),
                              (528, 8), (512 + 24, 80), (3 * 512 + 328, 99),
                              (3 * 512 + 336, 0), (3 * 512 + 344, 2)]:
            damaged = bytearray(original)
            struct.pack_into(">Q", damaged, offset, value)
            cases.append(damaged)
        for data in cases:
            self.index.write_bytes(data)
            self.cli("search", self.index, 36, success=False)
            self.cli("insert", self.index, 50, 10, success=False)
            self.assertEqual(self.index.read_bytes(), data)
        self.cli("extract", self.index, "output.csv", success=False)
        self.assertFalse((self.directory / "output.csv").exists())

    def test_overlapping_writer_processes(self):
        self.cli("create", self.index)
        processes = [subprocess.Popen([str(PROJECT / "project3"), "insert", str(self.index),
                                       str(i), str(i + 1)], stdout=subprocess.PIPE,
                                      stderr=subprocess.PIPE) for i in range(12)]
        for process in processes:
            out, err = process.communicate(timeout=30)
            self.assertEqual((process.returncode, out, err), (0, b"", b""))
        self.check_tree({i: i + 1 for i in range(12)})


if __name__ == "__main__":
    unittest.main(verbosity=2)
