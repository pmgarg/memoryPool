# Strata 1.0.0 — One-minute overview

This recording uses a Linux sample workload and synthetic English narration.

When a new frame arrives, will there be a buffer ready for it? Let's use Strata to find out.

We'll follow a Linux application that needs 97 buffers at once. Its current pool has room for 96.

Strata shows memory and CPU use for each process. You can inspect individual threads and buffers.

Look at the four-kilobyte row. All 96 blocks are in use, and the miss counter reads one.

The offline AI advisor suggests testing 120 blocks. Your team decides how much extra room to leave for bursts.

In Pool designer, we'll set the count to 128, then rebuild the program with the new library.

This time, the same 97 requests all fit, with 31 blocks still available and zero misses.

That's Strata. Measure the workload, size the pool, and check the result before you ship.
