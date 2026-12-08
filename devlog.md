# Project 3 development log

## December 3, 2026, 8:59 p.m. Central | Implementation session opening

Codex is implementing and testing the program in this session. The two supplied PDFs define the commands, block layout, and grading criteria. The separate course Git instructions, reference implementation, and testing.sh were requested. This log records the work as it happens.

Start with the header, node layout, create, and search. Test the bytes by reading them independently before implementing insertion. A key of zero must remain distinguishable from an unused key slot, so the reader must use the stored count. Each command will open the index afresh. An insert in one process has to be visible to a search in a new process.

## 9:02 p.m. | Language and repository choice

The user specified Java and supplied the repository URL after the opening entry. The remote contains a README and one initial commit. The working copy now builds on that commit. Use Java's ByteBuffer for the fixed-width big-endian records and FileChannel for seeking directly to a block. The project3 executable will launch the compiled Java class.

## 9:03 p.m. | Header and search check

Compiled with javac --release 11 -Xlint:all. A Python check compared the entire empty file to a separately packed 512-byte header. It then built a leaf with keys 0, 42, and 18446744073709551615. Separate Java search processes found all three values and reported the missing key. Creating over the index failed and left its bytes intact.

Next, split full nodes before descending. Splitting an internal node moves ten children to the new right sibling. Updating each moved child's parent field by seeking to its second eight-byte field avoids loading a fourth node alongside the parent and its two children.

## 9:04 p.m. | Insertion checkpoint

Inserted 2,300 ascending keys using the Java insertion method. A Python decoder followed the child block IDs, checked each parent ID and node's key count, and recovered all 2,300 pairs in order. All 255 nodes were reachable and every leaf was on the fourth level. A new launcher process found 2299,16093 after the writer closed. The reference files are still unavailable, so this checks the supplied file specification independently.

The remaining commands need an ordered walk. A recursive call that holds its parent's node would exceed the memory limit in the four-level tree already tested. Save the block IDs and loop index on descent, release the node, and reread its block on return.

## 9:06 p.m. | Implementation session close

All six commands are in place. A load, print, extract, and reload check returned the same three pairs in sorted order, including a maximum unsigned value. A second extract to the same filename failed and preserved the first output. The compiler initially flagged an unused lock variable. The channel now holds the lock until it closes and javac --release 11 -Xlint:all is clean.

## 9:06 p.m. | Verification session opening

The ascending insertion check always split along the right edge. It could miss an error shifting a parent that already has children to the right of a split. Test shuffled and descending keys against a sorted map, inspect the resulting bytes independently, and try corrupting valid files. Capture stdout, stderr, and exit status separately so an error cannot pass as a printed pair. Check the ZIP from a fresh directory after writing the run instructions.

## 9:08 p.m. | Independent test results

All eight local test groups passed. Each insertion order used 7,000 keys. The decoder checked every ID, parent link, record count, value, child range through ordered traversal, and leaf depth. Extracting each tree and loading the CSV into a new one reproduced every pair. The corruption tests changed fields on disk and checked that a failed insert preserved the damaged input. Twelve concurrent launcher processes inserted distinct keys into one file, and all twelve pairs survived.

The Python harness starts a separate process for each CLI call. It reads normal output and diagnostics through separate pipes and waits for each exit code. This caught a distinction a text-only test would miss: searching an empty index must fail, while printing that index succeeds with the same empty stdout.

## 9:09 p.m. | Verification session close

Unzipped a test archive into a fresh directory. The executable launcher compiled the source on first use, created an index, and returned 15,100 after insertion. All eight independent test groups passed again from that copy. Git recognized the extracted repository and tracked both the source and this log. A separate run loaded 50,000 shuffled rows under a 16 MiB Java heap. Its extracted CSV matched the expected sorted bytes by SHA-256.

These results cover the implementation and independent tests performed on December 3. The instructor's testing.sh, C reference implementation, and separate Git/Project Instructions PDF were absent from the supplied files and repository. Compatibility with those materials is still unverified.

## December 5, 2026 | Edge-case testing session opening

The assignment folder contains the two PDFs. Page 1 of the rubric mentions a Bash comparison script and a C reference program, so today's checks will use the published format and independently constructed indexes. The December 3 suite exercised large trees, but most of its split tests used small positive keys and files written by this program. Codex will test the exact 19-to-20-key boundary, splits around the unsigned midpoint, unused bytes in externally written blocks, output from late-detected invalid files, and protection of existing index paths. Capture failures before changing the Java code and rerun the checks on the submission archive.

### Reproduced four failures before editing the Java source

An independently constructed leaf had valid active fields and nonzero bytes in unused slots. Its first print succeeded. Inserting a second pair made an old unused child slot active, and reopening the index then failed. A CSV number padded with a NUL byte also passed because String.trim() removed the control byte. A separate test damaged the rightmost leaf after loading 4,000 rows. Print reported failure only after earlier pairs had already reached stdout. Finally, a search writing to a pipe whose reader was closed returned success. In that test the parent closes the read end before starting Java, so the result does not depend on process scheduling.

### Corrections and regression results

All four reproductions passed after the fixes. Leaf insertion now sets the newly active child pointer to zero. CSV parsing strips whitespace while preserving invalid control bytes for rejection. Print finishes validating the tree before emitting rows. Print and search check whether standard output accepted the data.

The suite now has 17 test groups. The 19-to-20-pair test checks the promoted key at exactly 2^63, both child counts via the independent decoder, and a byte-for-byte comparison after duplicate insertion. Another test connected one print process to a separate load process through an OS pipe. Both exited successfully and the destination contained exactly 5,000 expected pairs. Tests also rejected an unreachable block and a tree whose leaves were at different depths.

### Session close

The 17 test groups passed again after extracting the repository into a fresh directory. Git verified the repository objects and reported a clean working tree. In a separate run with a 16 MiB Java heap, 150,000 distinct keys covered both halves of the unsigned 64-bit range. Every extracted line matched the independent sorted result, and eight searches from new JVM processes returned the expected values. Small fixtures exposed issues that the December 3 bulk tests missed, particularly the unused pointer field and late output failure.

## December 6, 2026 | B-tree split and memory review

Yesterday's tests compared saved pairs and found a bug in a formerly unused child slot. They did not directly measure how many node objects were live during insertion. Today's review will exercise a full root, internal child, and leaf on one insertion path. Compare the file before and after, verify the parent IDs of moved children, and measure live nodes in a temporary instrumented build. The submitted Java source will use the same simple implementation unless a check exposes a defect.

### Split and lookup results

The new Python fixture builds an index independently from the Java writer. Its 231 nodes hold 2,109 pairs, with a full root, full rightmost internal node, and full rightmost leaf. One insert added four blocks and made the tree four levels tall. The decoder recovered all 2,110 pairs, verified parent links and a common leaf depth, and found the moved siblings' records and child pointers intact.

In a temporary copy of the Java program, the Node constructor recorded weak references and requested garbage collection at each allocation. With the interpreter and serial garbage collector, the cascading insert made 474 node allocations over its lifetime and peaked at three simultaneously live node objects. The probe observed a peak of one during search, print, and extract and two in a subsequent three-row load. On reopening the four-level file, the separate integrity check read 469 nodes including parent rereads. After that check the lookup itself read one node for a key in the root and four for the largest key. The program's lookup and its whole-file validation have different costs.

A trial checkout of December 3 commit b04e4fe contained both tracked source and devlog. Its launcher created an index and a new process recovered 15,100 after insertion. The prior-project archive contained only thread and semaphore examples, so the review required no imported code.

### Session close and remaining plan

All 18 independent test groups passed from an extracted repository with a clean working tree. The new test covered three splits in one insertion and checked the bytes in moved siblings. The observed three-node peak agreed with the split method's three node references. This session added a regression test and left the Java implementation as tested.

Two sessions are planned before the December 9 deadline. For the first, trace a small split by hand, predict the promoted key and the search paths for keys on either side, then compare those predictions to the stored block IDs. For the second, rehearse grading from the final ZIP in a clean directory. Run the six command examples, compare print and extract, rerun the suite, and verify the committed source and devlog against the final GitHub revision. Record the actual outcomes when those sessions take place.

## December 7, 2026 | Hand trace and code review

Yesterday's large fixture checked three splits in one insertion. Today, use a small tree that can be checked by hand. Start with keys 10 through 190 in steps of 10 and give each key the value key + 1. Before inserting 95, block 1 should hold all 19 pairs. The split should promote the tenth pair, 100,101, into new root block 2. Block 1 should then hold 10 through 90 and 95, and block 3 should hold 110 through 190. The searches for 95, 100, and 110 should visit blocks 2 then 1, block 2 alone, and blocks 2 then 3, respectively. Check these predictions against the index bytes and the actual lookup path.

Review the implementation for comments and duplicated insertion logic, then run the packaged tests.

### Trace results and session close

The independent block reader found the predicted pair 100,101 in block 2 and child pointers 1 and 3. A temporary build printed each block read by the search method. Searching for 95 visited 2 then 1 and returned 96. Searching for 100 stopped in 2 and returned 101. Searching for 110 visited 2 then 3 and returned 111. The missing key 99 followed the left branch and ended there.

Leaf insertion and promotion into a parent both shifted keys and values to make room. They now use one insertPair method so the shifts and count update stay together. The hand-traced index was byte-identical before and after the edit. A second comparison inserted 12,000 shuffled pairs with unsigned 64-bit keys. Both builds produced the same 925 index blocks, and both CSV exports matched the independently sorted rows.

All 18 test groups passed. The Java source, Python tests, and shell launcher contain no explanatory comments. The launcher starts with its shell interpreter directive. The remaining planned session is the final submission rehearsal.
