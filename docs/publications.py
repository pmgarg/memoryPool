"""Build the operator handbook, design specification and three standalone diagrams."""
from brief import d as arch, C, ink, muted, blue, green, line, white, pale, violet, teal
from reportlab.graphics import renderPDF,renderSVG
from reportlab.graphics.shapes import Drawing, Rect, String, Line, Polygon
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import simpleSplit,ImageReader
from pathlib import Path
pdfmetrics.registerFont(TTFont('Code','/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf'))
orange='#B95515'
coral='#FFF0DF'
ocean='#195CAC'
sky='#EAF3FF'
def flow(stem,heading,rows):
    d=Drawing(750,390)
    def box(x,y,w,h,color):
        d.add(Rect(x,390-y-h,w,h,rx=10,ry=10,fillColor=C(color),strokeColor=None))
    def txt(x,y,s,sz,col,b=False):
        d.add(String(x,390-y,s,fontName='Bold' if b else 'Regular',fontSize=sz,fillColor=C(col)))
    box(0,0,750,390,pale)
    txt(21,32,heading,17,ink,True)
    for n,(title,desc,right,sub) in enumerate(rows):
        y=49+n*84
        color,light=[(blue,violet),(ocean,sky),(green,teal),(orange,coral)][n]
        box(20,y,380,70,white)
        box(30,y+13,42,42,color)
        txt(42,y+40,'0'+str(n+1),15,white,True)
        txt(84,y+28,title,16,color,True)
        txt(84,y+50,desc,13,muted)
        box(430,y,300,70,light)
        txt(444,y+28,right,15,color,True)
        txt(444,y+50,sub,13,ink)
        d.add(Line(401,390-y-35,425,390-y-35,strokeColor=C(color),strokeWidth=1.8))
        d.add(Polygon([428,390-y-35,420,390-y-39,420,390-y-31],fillColor=C(color),strokeColor=None))
        if n<3:
            d.add(Line(51,390-y-70,51,390-y-82,strokeColor=C(color),strokeWidth=1.5))
    renderSVG.drawToFile(d,stem+'.svg')
    f=Path(stem+'.svg')
    f.write_text(f.read_text().replace('font-family: Regular','font-family: Arial, sans-serif').replace('font-family: Bold','font-weight: bold; font-family: Arial, sans-serif').replace('<title>...</title>','<title>'+heading+'</title>').replace('<desc>...</desc>','<desc>Four stages and their outcomes</desc>'))
    return d
alloc=flow('pool-flow','Buffer ownership from startup to return',[
('Initialize once','Touch payload and prepare free lists','Static storage','Per-process, aligned classes'),
('Select the smallest fit','Check size, alignment and capacity','Failure stays explicit','No implicit borrowing or heap fallback'),
('Check out one block','Pop a slot and update its peak','Optional trace','ID, tag, requested bytes and birth time'),
('Return to the same class','Validate the pointer and generation','Bounded release history','Keep the latest 16 to 256 returns')])
agent=flow('advisor-flow','A bounded analysis request',[
('Select a process','Freeze up to 60 recent measurements','Control the destination','Confirm each remote analysis'),
('Choose a diagnostic','CPU, heap, capacity or lifetime','Limit the model input','Question and available tools'),
('Evaluate evidence locally','Compute the facts on the portal host','Rank reviewed actions','Send one summary and action choices'),
('Present a recommendation','Verify the choice or use built-in rules','Operator decides','No automated edits or process control')])
W,H=595,842
M=42; inner=W-2*M
def start(name,title):
    global pdf,book,num
    pdf=Canvas(name+'.pdf',pagesize=(W,H));pdf.setTitle('Strata 1.0.0 | '+title)
    book=title;num=0
def rect(x,y,w,h,color,r=8):
    pdf.setFillColor(C(color));pdf.roundRect(x,H-y-h,w,h,r,fill=1,stroke=0)
def text(x,y,s,sz=11,col=ink,font='Regular'):
    pdf.setFillColor(C(col));pdf.setFont(font,sz);pdf.drawString(x,H-y,s)
def page(title,sub):
    global num,y
    if num:
        print(book,num,round(y))
        pdf.showPage()
    num+=1
    pdf.bookmarkPage('p'+str(num));pdf.addOutlineEntry(title,'p'+str(num))
    rect(M,28,24,24,blue,6);text(M+7,46,'S',15,white,'Bold')
    text(M+34,45,'STRATA   /   '+book.upper(),10,blue,'Bold')
    text(498,45,'1.0.0',10,muted,'Bold')
    text(M,95,title,25,ink,'Bold')
    y=120
    para(sub,12,muted,18)
    rect(M,796,inner,1,line,0)
    text(M,817,'LINUX    /    C11 + C++17     •     x86-64  and  AArch64',9,muted,'Bold')
    text(523,817,'%02d'%num,10,blue,'Bold')
def para(s,sz=10.8,col=ink,leading=16):
    global y
    for row in simpleSplit(s,'Regular',sz,inner):
        text(M,y,row,sz,col);y+=leading
    y+=7
def h(s):
    global y
    y+=11;text(M,y,s,14,blue,'Bold');y+=21
def code(s):
    global y
    rows=s.splitlines();rect(M,y,inner,len(rows)*12.5+17,ink,7)
    y+=18
    for row in rows:
        assert len(row)<92,row
        text(M+12,y,row,8.8,white,'Code');y+=12.5
    y+=9
def call(title,msg,bg=teal,color=green):
    global y
    rows=simpleSplit(msg,'Regular',10.4,inner-30)
    rect(M,y,inner,15*len(rows)+44,bg);y+=19
    text(M+13,y,title,11,color,'Bold');y+=17
    for row in rows:text(M+13,y,row,10.4);y+=15
    y+=16
def table(rows,first=141):
    global y
    for i,(a,b) in enumerate(rows):
        lines=simpleSplit(b,'Regular',10.1,inner-first-14)
        height=max(30,14*len(lines)+13)
        rect(M,y,inner,height,violet if not i else pale if i%2 else white,3)
        text(M+8,y+17,a,10.1,blue if not i else ink,'Bold')
        for j,t in enumerate(lines):text(M+first,y+17+j*14,t,10.1,blue if not i else muted,'Bold' if not i else 'Regular')
        y+=height+2
    y+=9
def figure(d):
    global y
    scale=inner/d.width
    pdf.saveState()
    pdf.translate(M,H-y-d.height*scale)
    pdf.scale(scale,scale);renderPDF.draw(d,pdf,0,0);pdf.restoreState();y+=d.height*scale+15
def screen(name):
    global y
    f=ImageReader(name+'.png')
    w,ht=f.getSize();height=inner*ht/w
    pdf.drawImage(f,M,H-y-height,inner,height)
    y+=height+12
def finish():
    print(book,num,round(y))
    pdf.showPage();pdf.save()
start('User-Manual','User manual')
page('Start Strata','Use the Linux workstation to design a pool, build an SDK, observe processes and investigate allocation pressure.')
h('1   Verify and unpack')
para('Use the SHA256SUMS file distributed alongside the downloads. Run the first command with the archive you received. Extract into a fresh directory and verify the files inside it.')
code('sha256sum -c --ignore-missing SHA256SUMS\ntar -xzf Strata-1.0.0-full-linux-x86_64.tar.gz\ncd strata\nsha256sum -c MANIFEST.sha256')
para('For the slim package, unzip Strata-1.0.0.zip instead of running tar. Both packages include four prebuilt SDKs under SDKs/.')
h('2   Check workstation requirements')
para('Use Linux x86-64, Python 3.10 or newer, GNU Make, GCC and G++ with C++17 support. The memory probe needs glibc 2.33 or newer. The tested build uses Debian 13. Build against your board sysroot before deployment. The full AI pack also needs libcurl.so.4 and libstdc++.')
h('3   Start the four-process demonstration')
code('python3 run.py --local-model     # full archive\n# Or run the following without the offline component\npython3 run.py')
para('Run only one command. Open http://127.0.0.1:3000 and wait for two samples. The demo uses ports 9411 to 9414. Stop it with Ctrl+C. For real endpoints use python3 portal.py with the same optional model flag.')
call('Before working with customer data','Use a trusted workstation and local browser. The portal is designed for one operator. Keep the unencrypted probe behind SSH. Never expose these services directly to the internet.',coral,orange)
page('Monitor a workload','Four independent Linux processes in the demo use synthetic workloads. All displayed counters come from the running processes.')
screen('monitor')
h('Read the live table')
para('Select a process row. The cards above it aggregate connected sources that report each metric. A process may exceed 100% CPU when it uses multiple cores. RSS totals can double-count shared pages. The headline allocation rate sums malloc and new.')
para('Filter by process, IP, port or PID. The pencil edits or removes a row. Pause freezes the browser display only. The probe and portal continue to sample. An unavailable or stale process is excluded from live totals.')
page('Configure the pool','Set the frame sizes and simultaneous buffer counts before deployment. Rebuilding never resizes a running process.')
screen('designer')
h('Prepare a reusable profile')
para('Add, edit or remove classes. Choose 64, 128 or 256 byte alignment. Every block size must be a unique positive multiple of that value. The designer accepts 1–24 classes, up to 262,144 slots and 512 MiB of payload. Account separately for metadata.')
para('Save profile stores settings in this browser. Export JSON creates a transferable profile. Import JSON accepts a previously saved file or profile.json from an SDK. Check the changes and select Save profile. Defaults restores the sample in the editor.')
page('Generate a deployable SDK','Choose features independently. Use the pool-only control for a release without trace history or a profiler.')
table([('Control','Effect on the generated build'),('Allocation tracing','Adds per-slot metadata and a ring of 16, 64, 128 or 256 release records per class.'),('Pool metrics','Makes counters available to the optional probe. The base C API always includes class counters.'),('CPU profiler','Samples the whole process and up to 256 threads.'),('Memory profiler','Enables RSS, main ELF sections, glibc estimates, heap interposition and the thread audit API.'),('Live HTTP API','Serves samples using strata.ini. With HTTP off, selected profilers emit JSON lines to stderr.'),('Pool only','Produces libstrata.a with C and PMR headers. No profiling library is required.')])
h('Build and verify')
para('Select Generate SDK, confirm x86-64 or AArch64, and choose Build & download. The optional prebuilt probe is libstrata_probe.so. Missing compilers produce a source archive. Use a new directory per profile to avoid mixing binaries and headers.')
code('make -B TARGET=x86_64 all examples\n./build/x86_64/example-c\n./build/x86_64/example-cpp\n# Cross-build with the GNU AArch64 Linux toolchain\nmake -B TARGET=aarch64 all examples')
para('Install gcc-aarch64-linux-gnu and g++-aarch64-linux-gnu on Debian for cross-building. Set CROSS to the compiler prefix if it differs. Set SYSROOT for a custom Make build, or STRATA_ARM_SYSROOT before starting the portal.')
call('Confirm the ABI','Check the board glibc and libstdc++ versions. Use the customer compiler and sysroot to rebuild when versions differ. The bundled ARM binaries were functionally tested in QEMU user mode.')
page('Integrate C and C++','Call st_init once before starting application workers. The storage is process-local and exists until exit.')
h('C11 • handle exhaustion explicitly')
code('#include "strata.h"\nint main(void) {\n    if (st_init()) return 1;\n    void *frame = st_alloc(4096, 64);\n    if (!frame) return 2;\n    /* Process the frame before returning ownership. */\n    return st_free(frame);\n}')
para('Use st_try_alloc and st_try_free for a single lock attempt. On EBUSY, retain ownership of a block whose return failed. Plan a bounded retry queue. Do not spin in a deadline-sensitive worker.')
h('C++17 • attach the resource to each container')
code('#include "strata.hpp"\n#include <vector>\nint main() {\n    if (st_init()) return 1;\n    strata::resource pool(105);  // optional trace tag\n    std::pmr::vector<float> samples(&pool);\n    samples.reserve(1024);\n    samples.resize(1024);\n}')
para('The resource must outlive its containers. Use PMR for nested strings too. Copies may choose the default resource unless given an explicit allocator. Reserve capacities before starting work. During growth a vector can hold the old and new block simultaneously.')
h('Link in the extracted SDK')
code('B=build/x86_64\ngcc -std=c11 -pthread -Iinclude -Wl,-E app.c "$B/libstrata.a" -o app-c\ng++ -std=c++17 -pthread -Iinclude -Wl,-E app.cpp "$B/libstrata.a" -o app')
call('Failure policy','A PMR miss throws std::bad_alloc. With exceptions disabled it terminates. Exception machinery may allocate. Prefer the C API for recoverable failures in critical paths.',coral,orange)
page('Connect processes and boards','Allocate one port per process. Keep the probe bound to loopback when using SSH.')
h('1   Start the probe with the application')
code('# strata.ini\nbind=127.0.0.1\nport=9411')
code('export B=build/x86_64\nSTRATA_CONFIG="$PWD/strata.ini" LD_PRELOAD="$PWD/$B/libstrata_probe.so" ./app\n# From a second terminal on the same machine\ncurl http://127.0.0.1:9411/v1/stats')
para('A compatible dynamically linked glibc binary can be relaunched with the probe alone for CPU and heap analysis. Pool metrics require linking libstrata.a and exporting its symbols with -Wl,-E. Avoid privileged, static, custom-allocator, sanitizer and fork-without-exec processes.')
h('2   Approve routes in targets.json on the portal host')
code('{\n  "direct": ["127.0.0.1:9411"],\n  "tunnels": [\n    {"ip":"192.0.2.20","port":9412,"user":"lab",\n     "jump":"ops@bastion.example","local":19412}\n  ]\n}')
para('Replace example addresses. Use unique local forwarding ports. Verify known hosts and keys on both hops. Configure SSH aliases in the operator account or point STRATA_SSH_CONFIG at a dedicated file. Confirm access with ssh -J ops@bastion.example lab@192.0.2.20.')
h('3   Start or restart the portal')
para('Run python3 portal.py and select Add process. Enter the board IP and probe port. For a tunnel also enter the approved jump host and board user. Removing a displayed row only affects this browser. To stop forwarding, remove its approved route and restart.')
page('Investigate performance','Choose the selected process and switch between Overview, Threads, Memory and Allocation trace.')
table([('Question','How to investigate'),('Class exhaustion','Look at peak occupancy and cumulative misses. If a class fills, review held blocks before raising its count. Larger classes remain reserved.'),('Hot worker','Compare thread CPU with frame latency and queue depth. The sampling thread contributes to CPU usage. Repeat without profiling.'),('Memory growth','Compare RSS and glibc heap estimates across comparable workload phases. Main executable static sections overlap resident pages. Never sum the three.'),('Heap traffic','Review malloc, free, new, delete, calloc and realloc rates separately. A busy heap can have stable total size.'),('Missing returns','Stop submissions, drain queues and export all records. Identify intentional persistent owners. Compare remaining IDs against a second scan.')])
h('Understand the trace export')
para('The display shows up to 12 oldest active blocks and 6 most recent returns per class. Export all records retrieves all occupied slots and retained release history. Each JSON page holds up to 1,024 slots. IDs are decimal strings. A zero freed_ms means active. Times are monotonic milliseconds on that board.')
para('The history ring wraps. Export while workers are idle for consistent reconciliation. A long-held buffer is a reason to inspect ownership, never proof of a leak. Pause does not drain the program.')
h('Run an independent heap audit')
para('In a memory-enabled SDK, link the probe for tests, include strata_heap.h and compare st_thread_heap() counters on the same thread before and after critical work. Repeat for each worker. See tests/noheap.cpp in the main package.')
call('Coverage boundary','Runtime interposition can miss private allocators, internal libc calls, optimized-away operations and direct system mappings. Treat a zero delta as evidence for the measured paths only.')
page('Use the performance advisor','Choose a process, provider and question. Select Analyze process to run a read-only review of the latest measurements.')
screen('advisor')
h('Check the evidence before acting')
para('The advisor selects a diagnostic and then ranks reviewed checks. It never changes a pool, executes model-generated commands or edits application code. The report includes the question, sample count, selected focus and source measurements. Store it as operational data.')
para('If the model is absent or its response is unsupported, the result is labeled Built-in checks. Only an explicit analysis request contacts a model. The selected process must have usable measurements.')
page('Configure an AI provider','Enable one provider per analysis. The optional model runs on the workstation, outside the profiled process.')
table([('Provider','Operator setup'),('Built-in checks','No service required. Runs the numerical checks locally.'),('Offline Qwen','Start with --local-model in the full bundle. Uses a private Unix socket and about 1 GiB of available host RAM.'),('Ollama','Start Ollama locally. Enter an installed instruction model from ollama list. Default http://127.0.0.1:11434. Set STRATA_OLLAMA_URL for another loopback URL.'),('Claude CLI','Install and sign in to Claude Code on the portal host. Enter a supported model ID. Strata disables CLI tools, sessions and MCP servers. The host CLI configuration still matters.'),('Anthropic','Enter the Claude model ID and one-time key or set ANTHROPIC_API_KEY on the operator host.'),('OpenAI','Choose a Chat Completions model and enter a one-time key or configure OPENAI_API_KEY.'),('Compatible API','Set STRATA_COMPATIBLE_URL to the approved base URL. Enter this URL, a model name and a key. A host key may be set using COMPATIBLE_API_KEY.')])
code('STRATA_COMPATIBLE_URL=https://models.example.org/v1 python3 portal.py')
para('Use HTTPS for external endpoints. Strata appends /chat/completions if needed. Set STRATA_COMPATIBLE_SCHEMA=1 for compatible providers supporting strict JSON schemas. Restart after changing the host environment.')
call('Review what you send','Remote providers and Claude CLI require confirmation. Up to two calls carry your question, available tools, a diagnostic summary and action choices. Avoid secrets in questions. Keys are excluded from saved profiles and reports. Provider retention rules and charges may apply.',coral,orange)
page('Troubleshooting and rollback','Resolve connectivity first, then verify that selected features were included in the SDK.')
table([('Symptom','Recovery'),('No probe response','Check STRATA_CONFIG, bind address, port and approved route. Test the local endpoint on the board. Restart a failed SSH tunnel by restarting the portal.'),('Stale sample','The portal has not received a new timestamp for over 3.5 seconds. Inspect process health and transport latency. Values are excluded until a fresh response arrives.'),('No class table','Confirm st_init succeeded and the executable exports st_stats and st_count. Enable pool metrics and load the matching probe.'),('Empty CPU rates','Wait for two samples. Confirm procfs is available and the corresponding feature is enabled.'),('Source-only ZIP','Check make and the target gcc, g++ and ar on the portal host. Rebuild in a fresh directory.'),('PMR failed','Check the alignment, maximum size and spare blocks during growth. Reduce peak demand or increase just the exhausted class.'),('AI fallback','Check the engine label, provider URL, model, sign-in and service quotas. A 401 status signals an authentication problem. No automatic retry is billed.'),('Wrong target','Inspect the ELF architecture and dependencies. Rebuild against the intended sysroot. Avoid mixing headers, binaries and profiles.')])
h('Deployment and rollback')
para('Keep the previous SDK, JSON profile, executable and service configuration as a unit. Stop producers and drain queues. Replace the executable with the matching configuration. Relaunch and verify counters before resuming input.')
para('If the diagnostic probe affects timing, relaunch without LD_PRELOAD. Restore the previous executable and matching files if the new pool is undersized. Never swap a live arena in place.')
finish()
start('Engineering-Design','Engineering design')
page('Architecture and boundaries','A generated static pool runs in each Linux process. The operator workstation builds the SDK, aggregates measurements and runs the optional advisor.')
figure(arch)
h('Build-time decisions')
para('The generator validates class sizes, counts, alignment, history length and feature flags. It expands a C macro into per-class arrays. The packaged header and binary form a single configuration contract. Publish them together and restart the application to change capacity.')
h('Runtime responsibilities')
para('The C11 library owns static payload, free lists and metadata. The C++17 memory resource delegates to it. An optional diagnostic shared object starts one sampling thread at launch. Only this thread serializes metrics and serves HTTP. The application still pays for enabled counters, clock reads and lock contention.')
h('Deployment boundary')
para('The portal runs on a trusted x86-64 Linux host. It polls approved direct or SSH routes once per second, retains 60 samples and builds the SDK using installed GNU toolchains. The optional LLM runs outside the customer binary.')
call('Scope of the release','Native x86-64 and AArch64 under QEMU user mode are the verified environments. No hard latency bound, hardware DMA behavior or universal zero-allocation guarantee is implied.',coral,orange)
page('Allocator and ownership','The smallest fitting class is the only candidate. An exhausted class fails even if larger blocks are available.')
figure(alloc)
h('Complexity and contention')
para('Class lookup scans at most 24 entries. A per-class pthread mutex protects an indexed free list. Pop and push are constant work after lookup and lock acquisition. Blocking operations can wait for another thread. The try forms make one mutex attempt and return EBUSY on contention.')
para('Busy slots form a circular doubly linked list in trace builds. A bounded read of the 12 oldest records takes one lock per class regardless of capacity. Full exports scan individual slots and should run after quiescence. The history ring wraps and keeps 16 to 256 returns per class.')
h('Why fixed classes')
para('Fixed classes isolate capacity and avoid external fragmentation inside a class. They trade off rounding waste and idle reserved capacity. Monotonic arenas suit whole-phase resets. Standard PMR pools can replenish from upstream. Per-core caches can reduce shared contention but strand capacity and require cross-core return policies.')
page('C and C++ contracts','All API names below are declared in include/strata.h, include/strata.hpp or the optional include/strata_heap.h.')
table([('Interface','Contract'),('st_init','Call once before workers. Initializes free lists and touches payload. Repeat returns EALREADY.'),('st_alloc / st_free','Return an aligned block or NULL. A zero-byte request uses one smallest slot. Returning NULL is harmless. Reused bytes are unspecified.'),('st_try_alloc','Returns zero on success. On error the output is NULL. EAGAIN before init, EINVAL for invalid arguments, E2BIG for oversize, EBUSY on contention and ENOSPC for a full class.'),('st_try_free','A failed lock leaves ownership unchanged. Foreign and interior pointers yield EINVAL. Returning a free slot gives EALREADY.'),('st_count / st_stats','Enumerate ascending classes. Counters include used blocks, high-water mark and cumulative exhaustion misses.'),('st_acquire / st_release','Trace only. Tag the owner and obtain a 64-bit generation ID. A mismatched ID on a busy slot yields ESTALE. Raw release cannot detect stale reuse.'),('st_active / st_history','Read one slot or a return by age. Age zero is newest. ENOENT indicates an empty slot or expired release.'),('st_oldest / st_recent','Copy bounded snapshots under a class lock. The caller provides storage. The return value is the record count.'),('strata::resource','Construct with an optional 32-bit owner tag. Explicitly pass its address to PMR containers. Equality is by resource identity.'),('st_thread_heap','Six cumulative thread-local counters in a memory-enabled probe. Compare snapshots on the same worker.')],145)
call('Ownership rule','Destroy C++ objects before releasing their storage. Never call free or delete on a pool pointer. Release only once, using its originating process and a matching generation when available.')
page('Sizing and target qualification','Size each class from the measured frame shape, queue depth, lifetime and overload policy. The supplied profile is an example.')
table([('Class','Default count and payload'),('64 B','512 blocks   /   32 KiB'),('256 B','256 blocks   /   64 KiB'),('1 KiB','128 blocks   /   128 KiB'),('4 KiB','96 blocks   /   384 KiB'),('16 KiB','64 blocks   /   1,024 KiB'),('64 KiB','32 blocks   /   2,048 KiB'),('Total','1,088 blocks   /   3,768,320 bytes of payload')])
h('Example • complex input samples')
para('Two channels × two components × two bytes × 2,048 samples gives 16,384 bytes per frame. At 1,000 frames/s and 8 ms hold time, start with eight queued frames. Add two producing, two consuming and four spare frames. This example reserves 16 blocks or 256 KiB. Verify under bursts and downstream stalls.')
h('Object storage measured with GNU size')
table([('Target','Pool object data + BSS, excluding the probe'),('x86-64','3,777,712 B release   /   3,903,760 B with default tracing'),('AArch64','3,777,760 B release   /   3,903,808 B with default tracing')])
para('Check the linker map and final executable. Static arrays provide contiguous virtual addresses only. Use a kernel driver and DMA mapping API for device buffers. Verify alignment, cache ownership, page faults and queue overload on the intended board. Application policy controls memory locking, scheduling and affinity.')
page('Telemetry and transport','The API is read-only. Requests return JSON and carry no buffer contents or virtual addresses.')
code('GET /v1/stats\nGET /v1/records?class=0&offset=0')
para('The first endpoint returns the cached sample with PID, process instance token and monotonic milliseconds. Feature groups are omitted when unavailable. First-sample rates are null. The second endpoint requires pool reporting and tracing. Increment the offset in steps of 1,024 below class capacity. The first page includes retained release history.')
table([('Field','Definition and limitations'),('cpu','100 × elapsed process CPU time / elapsed monotonic time from CLOCK_PROCESS_CPUTIME_ID. Includes sampling overhead.'),('threads','Up to 256 tasks. Read utime and stime ticks from /proc/self/task/TID/stat. Match start time with TID. Short-lived threads may disappear.'),('rss','Resident pages from /proc/self/statm times page size. Approximate and shared across processes.'),('data + bss','Named ELF64 sections of the main executable only. Shared libraries, stacks, TLS and other sections are excluded.'),('heap','glibc mallinfo2 uordblks + hblkhd estimate. Includes allocator overhead. Custom heaps and direct mappings may be absent.'),('rates','Changes in six observed entry counters per second. C++ allocation bypasses public malloc to avoid double counting. Interposition is glibc-specific.'),('classes','Payload utilization uses occupied block capacity divided by total capacity. Misses count fitting classes that were full.'),('active / recent','Oldest 12 outstanding and newest six returned records per class, as available.')])
para('The portal resets history on a process change or clock rollback. Stale records are excluded. Bind the probe to loopback, verify SSH host keys, and allow only intended routes. The built-in HTTP endpoints do not authenticate callers.')
page('Advisor design and data handling','The model is a decision aid. All calculated values and action text come from the application. The model can choose only recognized options.')
figure(agent)
h('Provider contract')
para('The advisor supports local Qwen on a private socket, local Ollama, Claude CLI, Anthropic Messages, OpenAI Chat Completions and an approved compatible service. The second model call ranks checked actions. The model receives no raw snapshots or executable tools. Unrecognized outputs fall back to deterministic checks.')
h('Data minimization')
para('The operator explicitly submits a question. For remote modes, each run requires confirmation. The question and selected summary can reach the provider. Strata excludes endpoint addresses, PID, thread identities, allocation IDs, raw buffers and keys from the generated prompts. Do not include confidential data in the question itself.')
call('Review policy','The advisor can suggest a capacity trial around 80% peak utilization. The threshold is a heuristic. The operator must review cost, verify the workload and explicitly generate and deploy any new SDK.',coral,orange)
page('Verification and release scope','Functional evidence covers native x86-64 Linux and AArch64 QEMU user mode. Results describe the supplied build and test fixtures.')
table([('Test area','Recorded result'),('SDK matrix','30 valid feature combinations per architecture. All 60 archives built and both examples ran in each configuration.'),('Concurrent pool use','Six threads, 120,000 successful allocation and return cycles per target. Independent randomized tests exercised 100,000 operations and ring wrap.'),('Heap audit','Six observed call counts remained unchanged over 10,000 successful PMR and C cycles per target. No whole-process guarantee.'),('Native diagnostics','Core and randomized tests passed AddressSanitizer and UndefinedBehaviorSanitizer. Single-attempt busy paths used injected contention.'),('Live monitoring','Four native processes, emulated ARM probe, one existing glibc executable, two-hop loopback OpenSSH forwarding and browser tests.'),('Local inference','Offline Qwen, local Ollama and an OpenAI-compatible Ollama endpoint completed inference.'),('Account-based services','Anthropic and OpenAI request contracts used simulated responses. Claude CLI options and invocation contract were checked. No customer accounts were used.')])
h('Local latency sample')
para('The native traced 4 KiB allocation and return pair measured 120 ns median and 131 ns p99 in one 100,000-sample, single-thread run. Its observed maximum was 91,414 ns. The empty timer baseline measured 20 ns median. Results include host scheduling noise. Repeat make benchmark on the target before setting a deadline.')
para('See docs/VERIFICATION.md for commands, docs/evidence for captured logs and docs/DESIGN.md for technical sources. Validate customer binaries, paid provider access and the actual board before field deployment.')
finish()
