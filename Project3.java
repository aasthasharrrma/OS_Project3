import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.EOFException;
import java.io.IOException;
import java.io.OutputStreamWriter;
import java.io.Writer;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Arrays;

public class Project3 {
    static final int BLOCK = 512;
    static final int DEGREE = 10;
    static final int MAX_KEYS = 2 * DEGREE - 1;
    static final byte[] MAGIC = "4348PRJ3".getBytes(StandardCharsets.US_ASCII);

    static class Node {
        long id;
        long parent;
        int count;
        long[] keys = new long[MAX_KEYS];
        long[] values = new long[MAX_KEYS];
        long[] children = new long[MAX_KEYS + 1];

        Node(long id, long parent) {
            this.id = id;
            this.parent = parent;
        }

        int position(long key) {
            int i = 0;
            while (i < count && Long.compareUnsigned(keys[i], key) < 0) {
                i++;
            }
            return i;
        }
    }

    final FileChannel file;
    long root;
    long next;

    static IOException invalid() {
        return new IOException("Invalid index file");
    }

    static ByteBuffer header(long root, long next) {
        ByteBuffer block = ByteBuffer.allocate(BLOCK);
        block.put(MAGIC).putLong(root).putLong(next);
        return block;
    }

    static void create(Path path) throws IOException {
        Files.write(path, header(0, 1).array(), StandardOpenOption.CREATE_NEW);
    }

    ByteBuffer readBlock(long id) throws IOException {
        ByteBuffer block = ByteBuffer.allocate(BLOCK);
        file.position(id * BLOCK);
        while (block.hasRemaining()) {
            if (file.read(block) < 0) {
                throw new EOFException("Incomplete index block");
            }
        }
        block.flip();
        return block;
    }

    void writeAt(long offset, ByteBuffer data) throws IOException {
        data.rewind();
        file.position(offset);
        while (data.hasRemaining()) {
            file.write(data);
        }
    }

    Project3(FileChannel file) throws IOException {
        this.file = file;
        ByteBuffer block = readBlock(0);
        for (byte b : MAGIC) {
            if (block.get() != b) {
                throw invalid();
            }
        }
        root = block.getLong();
        next = block.getLong();
        long size = file.size();
        if (size % BLOCK != 0 || next != size / BLOCK || root < 0 || root >= next
                || (root == 0) != (next == 1)) {
            throw invalid();
        }
    }

    Node readNode(long id, long parent) throws IOException {
        if (id <= 0 || id >= next) {
            throw invalid();
        }
        ByteBuffer block = readBlock(id);
        if (block.getLong() != id || block.getLong() != parent) {
            throw invalid();
        }
        long count = block.getLong();
        if (count < (parent == 0 ? 1 : DEGREE - 1) || count > MAX_KEYS) {
            throw invalid();
        }
        Node node = new Node(id, parent);
        node.count = (int) count;
        for (int i = 0; i < MAX_KEYS; i++) {
            node.keys[i] = block.getLong();
        }
        for (int i = 0; i < MAX_KEYS; i++) {
            node.values[i] = block.getLong();
        }
        for (int i = 0; i <= MAX_KEYS; i++) {
            node.children[i] = block.getLong();
        }
        return node;
    }

    void writeNode(Node node) throws IOException {
        ByteBuffer block = ByteBuffer.allocate(BLOCK);
        block.putLong(node.id).putLong(node.parent).putLong(node.count);
        for (long key : node.keys) {
            block.putLong(key);
        }
        for (long value : node.values) {
            block.putLong(value);
        }
        for (long child : node.children) {
            block.putLong(child);
        }
        writeAt(node.id * BLOCK, block);
    }

    Long search(long key) throws IOException {
        long id = root;
        long parent = 0;
        while (id != 0) {
            Node node = readNode(id, parent);
            int i = node.position(key);
            if (i < node.count && node.keys[i] == key) {
                return node.values[i];
            }
            parent = id;
            id = node.children[i];
        }
        return null;
    }

    void split(Node parent, int slot, Node left) throws IOException {
        Node right = new Node(next++, parent.id);
        right.count = DEGREE - 1;
        System.arraycopy(left.keys, DEGREE, right.keys, 0, right.count);
        System.arraycopy(left.values, DEGREE, right.values, 0, right.count);
        System.arraycopy(left.children, DEGREE, right.children, 0, DEGREE);

        for (long child : right.children) {
            if (child != 0) {
                ByteBuffer field = ByteBuffer.allocate(Long.BYTES);
                field.putLong(right.id);
                writeAt(child * BLOCK + Long.BYTES, field);
            }
        }

        for (int i = parent.count; i > slot; i--) {
            parent.keys[i] = parent.keys[i - 1];
            parent.values[i] = parent.values[i - 1];
            parent.children[i + 1] = parent.children[i];
        }
        parent.keys[slot] = left.keys[DEGREE - 1];
        parent.values[slot] = left.values[DEGREE - 1];
        parent.children[slot + 1] = right.id;
        parent.count++;
        left.count = DEGREE - 1;
        Arrays.fill(left.keys, left.count, MAX_KEYS, 0);
        Arrays.fill(left.values, left.count, MAX_KEYS, 0);
        Arrays.fill(left.children, DEGREE, MAX_KEYS + 1, 0);

        writeNode(left);
        writeNode(right);
        writeNode(parent);
    }

    void insert(long key, long value) throws IOException {
        if (search(key) != null) {
            throw new IllegalArgumentException("Duplicate key: " + Long.toUnsignedString(key));
        }
        long oldNext = next;
        Node node;
        if (root == 0) {
            root = next++;
            node = new Node(root, 0);
        } else {
            node = readNode(root, 0);
            if (node.count == MAX_KEYS) {
                Node parent = new Node(next++, 0);
                parent.children[0] = root;
                node.parent = parent.id;
                split(parent, 0, node);
                root = parent.id;
                node = parent;
            }
        }

        while (node.children[0] != 0) {
            int i = node.position(key);
            Node child = readNode(node.children[i], node.id);
            if (child.count == MAX_KEYS) {
                split(node, i, child);
                if (Long.compareUnsigned(key, node.keys[i]) > 0) {
                    child = readNode(node.children[i + 1], node.id);
                }
            }
            node = child;
        }

        int pos = node.position(key);
        for (int i = node.count; i > pos; i--) {
            node.keys[i] = node.keys[i - 1];
            node.values[i] = node.values[i - 1];
        }
        node.keys[pos] = key;
        node.values[pos] = value;
        node.count++;
        node.children[node.count] = 0;
        writeNode(node);
        if (next != oldNext) {
            writeAt(0, header(root, next));
        }
    }

    static class Walk {
        long nodes;
        int leafDepth = -1;
        boolean hasKey;
        long previous;
    }

    void walk(long id, long parent, int depth, Walk state, Writer out) throws IOException {
        if (depth >= Long.SIZE - Long.numberOfLeadingZeros(next)) {
            throw invalid();
        }
        Node node = readNode(id, parent);
        state.nodes++;
        boolean leaf = node.children[0] == 0;
        if (leaf) {
            if (state.leafDepth >= 0 && state.leafDepth != depth) {
                throw invalid();
            }
            state.leafDepth = depth;
        }
        for (int i = 0; i <= node.count; i++) {
            long child = node.children[i];
            if (leaf != (child == 0)) {
                throw invalid();
            }
            if (!leaf) {
                node = null;
                walk(child, id, depth + 1, state, out);
                node = readNode(id, parent);
            }
            if (i < node.count) {
                long key = node.keys[i];
                if (state.hasKey && Long.compareUnsigned(state.previous, key) >= 0) {
                    throw invalid();
                }
                state.hasKey = true;
                state.previous = key;
                if (out != null) {
                    out.write(pair(key, node.values[i]));
                    out.write('\n');
                }
            }
        }
    }

    void traverse(Writer out) throws IOException {
        Walk state = new Walk();
        if (root != 0) {
            walk(root, 0, 0, state, out);
        }
        if (state.nodes != next - 1) {
            throw invalid();
        }
    }

    void load(Path csv) throws IOException {
        try (BufferedReader in = Files.newBufferedReader(csv)) {
            String line;
            long row = 0;
            while ((line = in.readLine()) != null) {
                row++;
                String[] fields = line.split(",", -1);
                if (fields.length != 2) {
                    throw new IllegalArgumentException("CSV line " + row + ": expected key,value");
                }
                try {
                    insert(number(fields[0]), number(fields[1]));
                } catch (IllegalArgumentException e) {
                    throw new IllegalArgumentException("CSV line " + row + ": " + e.getMessage());
                }
            }
        }
    }

    static long number(String text) {
        String digits = text.strip();
        if (!digits.matches("[0-9]+")) {
            throw new IllegalArgumentException("Expected an unsigned decimal integer: " + text);
        }
        try {
            return Long.parseUnsignedLong(digits);
        } catch (NumberFormatException e) {
            throw new IllegalArgumentException("Integer exceeds 64 bits: " + text);
        }
    }

    static String pair(long key, long value) {
        return Long.toUnsignedString(key) + "," + Long.toUnsignedString(value);
    }

    static void run(String[] args) throws IOException {
        if (args.length < 2) {
            throw new IllegalArgumentException("Expected a command and an index filename");
        }
        String command = args[0];
        int count;
        switch (command) {
            case "create":
            case "print":
                count = 2;
                break;
            case "search":
            case "load":
            case "extract":
                count = 3;
                break;
            case "insert":
                count = 4;
                break;
            default:
                throw new IllegalArgumentException("Unknown command: " + command);
        }
        if (args.length != count) {
            throw new IllegalArgumentException("Incorrect arguments for " + command);
        }
        Path path = Path.of(args[1]);
        if (command.equals("create")) {
            create(path);
            return;
        }

        boolean writing = command.equals("insert") || command.equals("load");
        StandardOpenOption mode = writing ? StandardOpenOption.WRITE : StandardOpenOption.READ;
        try (FileChannel file = FileChannel.open(path, StandardOpenOption.READ, mode)) {
            file.lock(0, Long.MAX_VALUE, !writing);
            Project3 tree = new Project3(file);
            tree.traverse(null);
            switch (command) {
                case "print":
                    BufferedWriter stdout = new BufferedWriter(new OutputStreamWriter(System.out));
                    tree.traverse(stdout);
                    stdout.flush();
                    break;
                case "insert":
                    tree.insert(number(args[2]), number(args[3]));
                    break;
                case "search":
                    long key = number(args[2]);
                    Long value = tree.search(key);
                    if (value == null) {
                        throw new IllegalArgumentException("Key not found: " + args[2]);
                    }
                    System.out.println(pair(key, value));
                    break;
                case "load":
                    tree.load(Path.of(args[2]));
                    break;
                case "extract":
                    try (BufferedWriter out = Files.newBufferedWriter(Path.of(args[2]),
                            StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE)) {
                        tree.traverse(out);
                    }
                    break;
            }
            if ((command.equals("print") || command.equals("search")) && System.out.checkError()) {
                throw new IOException("Could not write to standard output");
            }
        }
    }

    public static void main(String[] args) {
        try {
            run(args);
        } catch (FileAlreadyExistsException e) {
            System.err.println("Error: file already exists: " + e.getFile());
            System.exit(1);
        } catch (NoSuchFileException e) {
            System.err.println("Error: file does not exist: " + e.getFile());
            System.exit(1);
        } catch (IOException | IllegalArgumentException e) {
            System.err.println("Error: " + e.getMessage());
            System.exit(1);
        }
    }
}
