# Project 3 development log

## December 3, 2026, 8:59 p.m. Central | Implementation session opening

Codex is implementing and testing the program in this session. The two supplied PDFs define the commands, block layout, and grading criteria. The separate course Git instructions, reference implementation, and testing.sh were requested. This log records the work as it happens.

Start with the header, node layout, create, and search. Test the bytes by reading them independently before implementing insertion. A key of zero must remain distinguishable from an unused key slot, so the reader must use the stored count. Each command will open the index afresh. An insert in one process has to be visible to a search in a new process.
