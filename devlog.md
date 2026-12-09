# Project 3 development log

## December 3, 2026 | Implementation and verification

### Implementation session opening

Codex began with the file header, node layout, and search. The first check was whether a fresh process could read an index written by another, including a record with key zero. The node's stored count distinguishes that record from an unused slot. The Java implementation built on the repository's initial README commit and used ByteBuffer for big-endian fields and FileChannel for direct block access.

### Implementation results

An independent Python fixture verified the 512-byte header and searches for 0, 42, and the maximum unsigned 64-bit key. After inserting 2,300 ascending keys, the decoder recovered every pair in order across 255 nodes, with every leaf at the fourth level. During a split the program updated moved children's parent IDs directly on disk. During traversal it released the parent node before descending and reread it on return. These choices kept whole nodes out of the recursive call stack.

All six commands worked in the initial round trip. A second extract preserved the existing output, and the compiler's unused lock-variable warning was resolved by holding the lock on the file channel until close.

### Verification session opening

Ascending keys filled the right edge of the tree. The next checks used descending and shuffled keys to exercise other split positions, and deliberately damaged files to test error handling. The test harness captured standard output, standard error, and each process's exit status separately. Both an empty print and a missing-key search can produce no output on stdout, but only the print should succeed.

### Verification results

All eight original test groups passed, including 7,000-key insertion orders, extract and reload, corrupt indexes, and twelve simultaneous writer processes. The suite passed again from a freshly extracted ZIP containing the tracked source and devlog. A separate load of 50,000 shuffled rows under a 16 MiB heap produced the expected sorted CSV checksum.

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

## December 8, 2026 | Final submission rehearsal

Yesterday's trace checked insertion and lookup. Today's question is whether someone receiving only the ZIP can reproduce the results. Start in a fresh directory, run all six assignment commands from the archived launcher, and compare the printed and extracted pairs against an independently written answer. Then run the full suite, inspect the tracked files and commit history, and check that the ZIP opens as a clean Git repository.

### Rehearsal results and session close

The archived launcher compiled the Java source on first use in a fresh directory whose name contained a space. Separate command invocations created an index, inserted 15,100, and found it after reopening the file. Loading 22,8 and 4,90 produced the expected three rows in ascending key order. Print and extract matched the expected bytes, and loading the export into a second index reproduced them.

Recreating the existing index and extracting over the existing CSV both failed and preserved the original bytes. A search for missing key 16 produced a diagnostic and a nonzero exit status. All 18 independent test groups passed from the extracted repository. Git verified the repository objects, the executable launcher, and the tracked Java source and devlog. The working tree was clean after testing. The rehearsal required no changes to the program.
