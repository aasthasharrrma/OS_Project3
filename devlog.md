# Project 3 development log

## December 3, 2026, 8:59 p.m. Central | Implementation session opening

Codex is implementing and testing the program in this session. The two supplied PDFs define the commands, block layout, and grading criteria. The separate course Git instructions, reference implementation, and testing.sh were requested. This log records the work as it happens.

Start with the header, node layout, create, and search. Test the bytes by reading them independently before implementing insertion. A key of zero must remain distinguishable from an unused key slot, so the reader must use the stored count. Each command will open the index afresh. An insert in one process has to be visible to a search in a new process.

## 9:02 p.m. | Language and repository choice

The user specified Java and supplied the repository URL after the opening entry. The remote contains a README and one initial commit. The working copy now builds on that commit. Use Java's ByteBuffer for the fixed-width big-endian records and FileChannel for seeking directly to a block. The project3 executable will launch the compiled Java class.

## 9:03 p.m. | Header and search check

Compiled with javac --release 11 -Xlint:all. A Python check compared the entire empty file to a separately packed 512-byte header. It then built a leaf with keys 0, 42, and 18446744073709551615. Separate Java search processes found all three values and reported the missing key. Creating over the index failed and left its bytes intact.

Next, split full nodes before descending. Splitting an internal node moves ten children to the new right sibling. Updating each moved child's parent field by seeking to its second eight-byte field avoids loading a fourth node alongside the parent and its two children.
