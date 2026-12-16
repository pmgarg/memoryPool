# Strata 1.0.0 — Will every frame fit?

A narrated walkthrough of the Linux memory pool, monitoring tools and performance advisor. The recording uses sample workloads and synthetic English narration.

## 00:00  Strata

When a new frame arrives, will there be a buffer ready for it? Let's use Strata to find out.

We'll follow a Linux application that needs 97 buffers at once. Its current pool has room for 96.

We'll find the missed request, change the design, and run the same test again.


## 00:18  Live monitor

Here are four Linux processes running sample workloads. The dashboard refreshes every second.

The cards at the top show how much processor time and memory they're using, and how often they ask the heap for more space.

Let's select the FFT engine. Now the panel below the table follows just this process.

The purple bars show how many blocks are in use. Each little gray marker shows the busiest point so far.

Open Threads to see which worker is using the most CPU time. A hundred percent means one fully occupied core.

Under Memory, the resident set tells us how much of the process is in physical memory.

The heap estimate and static data answer different questions. These figures overlap, so don't add them together.

On the right, we can see calls to malloc and free, and C++ new and delete, every second.

Even if memory usage looks steady, a lot of allocating and freeing can still be going on.


## 01:18  How the pool works

Think of a memory pool as a set of trays. Each tray holds blocks of one size, ready to reuse.

Our frame needs 3,500 bytes. Strata chooses the smallest block that fits, which is 4,096 bytes.

When the application returns that block, another frame can use it. Larger blocks stay available for other jobs.

If the tray is full, Strata reports the failure. It won't silently switch to the heap.


## 01:46  Connect a process

Let's connect our frame recorder. Each process has its own address and port in the monitoring setup.

The probe reads its settings from a configuration file. Here we're using a local connection on port 9415.

For a remote board, an approved SSH jump server can forward the connection. Your SSH keys stay on the workstation.

Choose Add process. The recorder now appears alongside the other four.


## 02:14  Find the missed request

Look at the four-kilobyte row. All 96 blocks are in use, and the miss counter reads one.

That last frame couldn't get a buffer. There was still plenty of memory in other classes.

Before adding more space, let's check who is holding those blocks.

In Allocation trace, each block has an ID, an owner tag, a size, and a timestamp.

Pause freezes the display. The application keeps running. Export the records to review all active blocks and the recent returns.

A long lifetime alone doesn't prove a leak. Drain the queues, then check which IDs are still outstanding.


## 02:50  Performance advisor

Now let's ask the advisor which pool class needs more capacity.

I'll use the offline model, so this analysis stays on the workstation.

The model chooses a diagnostic. Strata calculates the measurements, then the model selects a suggested next step.

The advisor suggests testing 120 blocks. We can download the report to share the reasoning. No settings have changed.

You can also use local Ollama, the Claude command line, Anthropic, OpenAI, or a compatible service.

For a custom service, enter the approved address, model name, and key. Confirm before sending a question and summary.

If you prefer to work without a model, the built-in checks are available too.


## 03:35  Redesign the pool

Here's Pool designer. I'll allow a little extra room for bursts and raise the block count from 96 to 128.

That's 32 extra blocks. At four kilobytes each, the change costs 128 kilobytes of additional buffer space.

You can add or remove classes, adjust alignment, and choose how many recent returns to keep.

Save the profile in this browser, or export it as a JSON file so a teammate can import the same design.

For this test, I'll keep allocation tracing, pool metrics, CPU and memory profiling, and the live connection enabled.


## 04:15  Build and integrate

Choose Generate SDK. You can build for 64-bit Intel or AMD systems, or for 64-bit ARM.

I'll build for this Linux workstation. The download includes the library, headers, source code, configuration, and examples.

In C, initialize the pool once, request a block, check the result, and return it when you're finished.

If a worker can't wait for a lock, use the try functions and handle a busy result explicitly.

In C++, pass the Strata memory resource to a PMR vector. Reserve space before the processing loop.

Ordinary containers can still use the heap. Use pool-aware types throughout your data structures.

For a compatible Linux binary, the optional probe can measure CPU and heap activity when you launch it.

To see pool statistics as well, link the pool library and export its symbols.


## 05:10  Verify the change

I've rebuilt the recorder with the new library and restarted it. Let's check the same 97 requests.

All 97 now fit. The peak is about 76 percent, there are 31 blocks left, and the miss count is zero.

That's the result for this workload. Repeat the test with your busiest input before choosing the final size.


## 05:33  Prepare for release

When you're ready to deploy, select Pool only. That removes tracing, the profiling library, and the live network service from the new build.

The test suite also checks for heap calls. Across ten thousand successful C and PMR cycles, all six observed counters stayed unchanged.

These checks ran on native Linux and emulated ARM. Verify timing and device behavior on your own board.

That's Strata. Measure the workload, size the pool, and check the result before you ship.

