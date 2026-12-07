import os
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


def full_right_path():
    blocks = [b""]
    pairs = {}

    def build(parent, level, rightmost):
        block_id = len(blocks)
        blocks.append(b"")
        count = 19 if rightmost else 9
        entries = []
        children = []
        for i in range(count + 1):
            if level > 1:
                children.append(build(block_id, level - 1, rightmost and i == count))
            if i < count:
                key = 2 * len(pairs)
                pairs[key] = MAX - key
                entries.append((key, pairs[key]))
        blocks[block_id] = node(block_id, parent, entries, children)
        return block_id

    root = build(0, 3, True)
    blocks[0] = header(root, len(blocks))
    return b"".join(blocks), pairs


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

    def test_one_insert_splits_three_levels(self):
        original, expected = full_right_path()
        self.index.write_bytes(original)
        self.assertEqual(self.check_tree(expected), 3)
        self.cli("insert", self.index, MAX, 0)
        expected[MAX] = 0
        self.assertEqual(self.check_tree(expected), 4)
        updated = self.index.read_bytes()
        self.assertEqual(len(updated), len(original) + 4 * 512)
        parent = 1
        for _ in range(2):
            children = struct.unpack_from(">20Q", original, parent * 512 + 328)
            for block in children[10:19]:
                offset = block * 512
                new_parent, = struct.unpack_from(">Q", updated, offset + 8)
                self.assertNotEqual(new_parent, parent)
                self.assertEqual(updated[offset + 16:offset + 512], original[offset + 16:offset + 512])
            parent = children[-1]
        for key in (0, 18, max(k for k in expected if k < MAX), MAX):
            self.assertEqual(self.cli("search", self.index, key), f"{key},{expected[key]}\n")

    def test_exact_root_split_at_unsigned_midpoint(self):
        midpoint = 1 << 63
        keys = list(range(midpoint - 9, midpoint + 10))
        expected = {key: MAX - key for key in keys}
        self.index.write_bytes(header(1, 2) + node(1, 0, list(expected.items())))
        self.assertEqual(self.check_tree(expected), 1)
        full_root = self.index.read_bytes()
        self.cli("insert", self.index, midpoint, 0, success=False)
        self.assertEqual(self.index.read_bytes(), full_root)
        self.cli("insert", self.index, 0, MAX)
        expected[0] = MAX
        self.assertEqual(self.check_tree(expected), 2)
        data = self.index.read_bytes()
        _, root, next_block = struct.unpack_from(">8sQQ", data)
        self.assertEqual(next_block, 4)
        self.assertEqual(struct.unpack_from(">QQ", data, root * 512 + 16), (1, midpoint))
        for key in (0, midpoint - 1, midpoint, midpoint + 1):
            self.assertEqual(self.cli("search", self.index, key), f"{key},{expected[key]}\n")
        self.cli("insert", self.index, midpoint, 123, success=False)
        self.assertEqual(self.index.read_bytes(), data)

    def test_nonzero_unused_fields_in_external_leaf(self):
        data = bytearray(header(1, 2) + node(1, 0, [(3, 90)]))
        data[24:512] = b"\xa5" * 488
        for start, end in [(32, 176), (184, 328), (344, 488), (488, 512)]:
            data[512 + start:512 + end] = b"\xa5" * (end - start)
        self.index.write_bytes(data)
        self.assertEqual(self.cli("print", self.index), "3,90\n")
        self.cli("insert", self.index, 1, 20)
        self.assertEqual(self.cli("print", self.index), "1,20\n3,90\n")
        self.check_tree({1: 20, 3: 90})

    def test_invalid_final_block_never_emits_pairs(self):
        self.cli("create", self.index)
        csv = self.directory / "wide.csv"
        csv.write_text("".join(f"{k},{MAX - k}\n" for k in range(4000)))
        self.cli("load", self.index, csv)
        data = bytearray(self.index.read_bytes())
        _, block, _ = struct.unpack_from(">8sQQ", data)
        while True:
            count, = struct.unpack_from(">Q", data, block * 512 + 16)
            child, = struct.unpack_from(">Q", data, block * 512 + 328 + 8 * count)
            if child == 0:
                break
            block = child
        struct.pack_into(">Q", data, block * 512 + 8, 0)
        self.index.write_bytes(data)
        self.assertEqual(self.cli("print", self.index, success=False), "")
        self.cli("extract", self.index, "partial.csv", success=False)
        self.assertFalse((self.directory / "partial.csv").exists())
        self.cli("load", self.index, csv, success=False)
        self.assertEqual(self.index.read_bytes(), data)

    def test_csv_controls_and_empty_load(self):
        self.cli("create", self.index)
        csv = self.directory / "input.csv"
        before = self.index.read_bytes()
        csv.write_bytes(b"")
        self.cli("load", self.index, csv)
        self.assertEqual(self.index.read_bytes(), before)
        for row in (b"\x001,2\n", b"1,2\x00\n", b"1,\xff\n"):
            csv.write_bytes(row)
            self.cli("load", self.index, csv, success=False)
            self.assertEqual(self.index.read_bytes(), before)
        csv.write_bytes(b"  0001,\t0005  \r\n2,18446744073709551615")
        self.cli("load", self.index, csv)
        self.check_tree({1: 5, 2: MAX})

    def test_protect_existing_paths_and_aliases(self):
        path = self.directory / "index with spaces.idx"
        path.write_bytes(fixture())
        alias = self.directory / "alias.csv"
        alias.symlink_to(path)
        for target in (path, alias):
            self.cli("create", target, success=False)
            self.cli("extract", path, target, success=False)
            self.assertEqual(path.read_bytes(), fixture())
        self.assertTrue(alias.is_symlink())
        self.cli("extract", path, "export with spaces.csv")
        expected = "".join(f"{k},{7 * k}\n" for k in range(37))
        self.assertEqual((self.directory / "export with spaces.csv").read_text(), expected)

    def test_closed_stdout_pipe_reports_failure(self):
        self.index.write_bytes(fixture())
        for command in [("search", self.index, 0), ("print", self.index)]:
            read_fd, write_fd = os.pipe()
            os.close(read_fd)
            with os.fdopen(write_fd, "wb") as output:
                result = subprocess.run([str(PROJECT / "project3"), *map(str, command)],
                                        stdout=output, stderr=subprocess.PIPE, timeout=30)
            self.assertNotEqual(result.returncode, 0)
            self.assertTrue(result.stderr.strip())

    def test_interleaved_restarts_with_full_width_keys(self):
        rng = random.Random(1205)
        keys = [0, MAX, (1 << 63) - 1, 1 << 63]
        keys.extend(rng.sample(range(1, 100000), 60))
        keys.extend(rng.getrandbits(64) for _ in range(436))
        expected = {}
        csv = self.directory / "batch.csv"
        self.cli("create", self.index)
        for offset in range(0, len(keys), 50):
            batch = keys[offset:offset + 50]
            values = {key: rng.getrandbits(64) for key in batch}
            csv.write_text("".join(f"{k},{values[k]}\n" for k in batch[1:]))
            self.cli("insert", self.index, batch[0], values[batch[0]])
            self.cli("load", self.index, csv)
            expected.update(values)
            self.check_tree(expected)
            key = rng.choice(list(expected))
            self.assertEqual(self.cli("search", self.index, key), f"{key},{expected[key]}\n")
            before = self.index.read_bytes()
            self.cli("insert", self.index, key, 0, success=False)
            self.assertEqual(self.index.read_bytes(), before)

    def test_pipe_print_into_another_load(self):
        source = self.directory / "source.idx"
        csv = self.directory / "source.csv"
        expected = {key: MAX - key for key in range(5000)}
        csv.write_text("".join(f"{k},{v}\n" for k, v in reversed(list(expected.items()))))
        self.cli("create", source)
        self.cli("load", source, csv)
        self.cli("create", self.index)
        with subprocess.Popen([str(PROJECT / "project3"), "print", str(source)],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE) as producer:
            try:
                consumer = subprocess.run([str(PROJECT / "project3"), "load", str(self.index),
                                           "/dev/stdin"], stdin=producer.stdout, capture_output=True,
                                          timeout=30)
            finally:
                producer.stdout.close()
            producer.wait(timeout=30)
            self.assertEqual((producer.returncode, producer.stderr.read()), (0, b""))
        self.assertEqual((consumer.returncode, consumer.stdout, consumer.stderr), (0, b"", b""))
        self.check_tree(expected)

    def test_orphan_blocks_and_uneven_leaf_depths(self):
        original = fixture()
        orphan = header(3, 6) + original[512:] + node(5, 3, [(50 + k, k) for k in range(9)])
        unbalanced = bytearray(header(3, 16) + original[512:4 * 512])
        separators = [(100 + 10 * i, i) for i in range(10)]
        unbalanced.extend(node(4, 3, separators, list(range(5, 16))))
        for i in range(11):
            first = 91 + 10 * i
            unbalanced.extend(node(5 + i, 4, [(first + j, j) for j in range(9)]))
        for data in [orphan, unbalanced]:
            self.index.write_bytes(data)
            self.cli("search", self.index, 0, success=False)
            self.assertEqual(self.cli("print", self.index, success=False), "")
            self.cli("insert", self.index, MAX, MAX, success=False)
            self.assertEqual(self.index.read_bytes(), data)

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
