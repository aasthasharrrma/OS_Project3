# OS_Project3

A command-line, file-backed B-tree index for CS4348 Project 3. The program requires a JDK, version 11 or later. On macOS or Linux, the launcher compiles Project3.java when needed.

```sh
./project3 create test.idx
./project3 insert test.idx 15 100
./project3 search test.idx 15
printf '22,8\n4,90\n' > input.csv
./project3 load test.idx input.csv
./project3 print test.idx
./project3 extract test.idx output.csv
```

Search prints `15,100` for the example above. Print and extract produce one pair per line in ascending key order. Create and extract require a new destination. Errors go to standard error and return a nonzero exit status.

Keys and values are unsigned decimal integers from 0 through 18446744073709551615. Keys are unique. Inserting a duplicate reports an error and preserves the existing value. CSV files contain two numbers per line with no header. Load inserts rows in order and stops at the first error, keeping earlier successful rows.

## Storage

Block 0 holds the header. Each following 512-byte block holds one node, using eight-byte big-endian fields. A node can contain up to 19 pairs. Insertion splits a full child before descending. During a split, the program holds the parent, the original child, and its new sibling. It updates moved children's parent IDs directly on disk.

The program checks the stored tree when opening an index for a command. That integrity check visits every node. The subsequent key lookup follows one child per level. Ordered traversal saves block IDs and positions, then rereads a parent after visiting a child. Each command opens and closes its own file channel.

## Build and test

To compile and run directly with Java, use the following commands in the project directory.

```sh
javac --release 11 Project3.java
java Project3 print test.idx
```

The independent test suite requires Python 3 and a JDK. It compiles the Java source, runs the commands in temporary directories, and checks both command output and raw index blocks.

```sh
python3 test_project3.py
```
