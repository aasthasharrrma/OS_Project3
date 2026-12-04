import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.EOFException;
import java.io.IOException;
import java.io.OutputStreamWriter;
import java.io.Writer;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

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

    static long number(String text) {
        String digits = text.trim();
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
        Path path = Path.of(args[1]);
        if (command.equals("create") && args.length == 2) {
            create(path);
        } else if (command.equals("search") && args.length == 3) {
            try (FileChannel file = FileChannel.open(path, StandardOpenOption.READ)) {
                Project3 tree = new Project3(file);
                long key = number(args[2]);
                Long value = tree.search(key);
                if (value == null) {
                    throw new IllegalArgumentException("Key not found: " + args[2]);
                }
                System.out.println(pair(key, value));
            }
        } else {
            throw new IllegalArgumentException("Unknown command or incorrect arguments");
        }
    }

    public static void main(String[] args) {
        try {
            run(args);
        } catch (IOException | IllegalArgumentException e) {
            System.err.println("Error: " + e.getMessage());
            System.exit(1);
        }
    }
}
