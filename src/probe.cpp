#include "strata_config.h"
#include <cstdio>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <cerrno>
#include <cstdarg>
#include <pthread.h>
#include <unistd.h>
#include <fcntl.h>
#include <poll.h>
#include <arpa/inet.h>
#include <dirent.h>
#include <malloc.h>
#include <elf.h>
#include <clocale>
#if ST_LIVE_POOL
#include "strata.h"
#pragma weak st_stats
#pragma weak st_count
#if ST_TRACE
#pragma weak st_active
#pragma weak st_history
#pragma weak st_oldest
#pragma weak st_recent
#endif
#endif
#if ST_MEMORY
extern thread_local bool st_observer;
extern unsigned long long st_calls(unsigned);
#endif
namespace {
using U=unsigned long long;
U now() {
    timespec ts{};
    clock_gettime(CLOCK_MONOTONIC,&ts);
    return ts.tv_sec*1000000000ULL+ts.tv_nsec;
}
struct Json {
    char buf[262144];
    size_t len;
    void add(const char *fmt,...) __attribute__((format(printf,2,3))) {
        if (len>=sizeof buf) return;
        va_list args;
        va_start(args,fmt);
        int k=vsnprintf(buf+len,sizeof buf-len,fmt,args);
        va_end(args);
        if (k>=0) len+=k;
    }
} snapshot;
#if ST_CPU
struct Sample {int tid; U start,ticks; char name[32];};
constexpr size_t limit=256;
struct Batch { Sample threads[limit]; size_t n; bool truncated; } last;
bool read_task(int tid,Sample &s) {
    char path[80],buf[2048];
    snprintf(path,sizeof path,"/proc/self/task/%d/stat",tid);
    int fd=open(path,O_RDONLY|O_CLOEXEC);
    if (fd<0) return false;
    auto n=read(fd,buf,sizeof buf-1);
    close(fd);
    if (n<=0) return false;
    buf[n]=0;
    char *a=strchr(buf,'('),*b=strrchr(buf,')');
    if (!a||!b||b<=a||!b[1]) return false;
    *b=0;
    s.tid=tid;
    size_t i=0;
    for (++a;*a&&i<sizeof s.name-1;a++)
        s.name[i++]=(*a>=32 && *a<127 && *a!='"' && *a!='\\') ? *a : '_';
    s.name[i]=0;
    char *rest=nullptr;
    char *t=strtok_r(b+1," ",&rest);
    for (int f=3;t;t=strtok_r(nullptr," ",&rest),++f) {
        if (f==14) s.ticks=strtoull(t,nullptr,10);
        if (f==15) s.ticks+=strtoull(t,nullptr,10);
        if (f==22) {s.start=strtoull(t,nullptr,10);return true;}
    }
    return false;
}
void cpu(Json &j,double dt) {
    Batch cur{};
    static U prev_cpu=0,prev_wall=0;
    timespec pc{};
    U wall=now();
    bool valid=clock_gettime(CLOCK_PROCESS_CPUTIME_ID,&pc)==0;
    U elapsed=pc.tv_sec*1000000000ULL+pc.tv_nsec;
    DIR *dir=opendir("/proc/self/task");
    if (dir) {
        while (auto *e=readdir(dir)) {
            int id=atoi(e->d_name);
            if (!id) continue;
            if (cur.n==limit) {cur.truncated=true; break;}
            if (read_task(id,cur.threads[cur.n])) ++cur.n;
        }
        closedir(dir);
    }
    auto pct=[dt,&j](Sample &s,Sample *p) {
        if (!p || !dt || s.start!=p->start || s.ticks<p->ticks) j.add("null");
        else j.add("%.2f",(s.ticks-p->ticks)*100.0/sysconf(_SC_CLK_TCK)/dt);
    };
    j.add(",\"cpu\":");
    if (!valid || !prev_wall || wall<=prev_wall || elapsed<prev_cpu) j.add("null");
    else j.add("%.2f",(elapsed-prev_cpu)*100.0/(wall-prev_wall));
    prev_wall=valid ? wall : 0;
    prev_cpu=elapsed;
    j.add(",\"threads_truncated\":%s,\"threads\":[",cur.truncated?"true":"false");
    for (size_t i=0;i<cur.n;i++) {
        auto &s=cur.threads[i];
        Sample *prev=nullptr;
        for (size_t k=0;k<last.n;k++)
            if (s.tid==last.threads[k].tid) {prev=&last.threads[k];break;}
        j.add("%s{\"tid\":%d,\"name\":\"%s\",\"cpu\":",i?",":"",s.tid,s.name);
        pct(s,prev);
        j.add("}");
    }
    j.add("]");
    last=cur;
}
#endif
#if ST_MEMORY
// Sum the main executable's named writable data and zero-fill sections.
bool elf_sections(U &data,U &bss) {
    int fd=open("/proc/self/exe",O_RDONLY|O_CLOEXEC);
    if (fd<0) return false;
    Elf64_Ehdr h{};
    auto get=[&](void *p,size_t n,U off){return pread(fd,p,n,off)==ssize_t(n);};
    bool ok=get(&h,sizeof h,0) && !memcmp(h.e_ident,ELFMAG,SELFMAG) &&
        h.e_ident[EI_CLASS]==ELFCLASS64 && h.e_shnum && h.e_shstrndx<h.e_shnum;
    Elf64_Shdr names{},s{};
    auto section=[&](int i,Elf64_Shdr &v){return get(&v,sizeof v,h.e_shoff+i*sizeof v);};
    ok=ok && section(h.e_shstrndx,names);
    for (int i=0;ok && i<h.e_shnum;i++) {
        ok=section(i,s);
        if (!ok || !(s.sh_flags & SHF_ALLOC)) continue;
        char name[7]{};
        if (!get(name,6,names.sh_offset+s.sh_name)) continue;
        if (!strcmp(name,".data")) data+=s.sh_size;
        if (!strcmp(name,".bss")) bss+=s.sh_size;
    }
    close(fd);
    return ok;
}
void memory(Json &j,double dt) {
    static U data=0,bss=0,previous[6]{};
    static bool known=elf_sections(data,bss);
    if (known) j.add(",\"data\":%llu,\"bss\":%llu",data,bss);
    FILE *fp=fopen("/proc/self/statm","re");
    unsigned long pages,rss;
    if (fp) {
        if (fscanf(fp,"%lu %lu",&pages,&rss)==2)
            j.add(",\"rss\":%lu",rss*sysconf(_SC_PAGESIZE));
        fclose(fp);
    }
    auto m=mallinfo2();
    j.add(",\"heap\":%zu,\"rates\":{",m.uordblks+m.hblkhd);
    const char *names[]={"malloc","free","new","delete","calloc","realloc"};
    for (int i=0;i<6;i++) {
        U v=st_calls(i);
        j.add("%s\"%s\":",i?",":"",names[i]);
        if (dt) j.add("%.1f",(v-previous[i])/dt);
        else j.add("null");
        previous[i]=v;
    }
    j.add("}");
}
#endif
#if ST_LIVE_POOL && ST_TRACE
void record(Json &j,const st_record &r,size_t index,bool comma) {
    j.add("%s{\"class\":%zu,\"id\":\"%llu\",\"slot\":%zu,\"tag\":%u,\"bytes\":%zu,"
          "\"born_ms\":%llu,\"freed_ms\":%llu}",comma?",":"",index,(U)r.id,r.slot,r.tag,
          r.requested,(U)r.born_ns/1000000,(U)r.freed_ns/1000000);
}
#endif
U instance;
void sample(Json &j) {
    static U before=0;

    U t=now();
    [[maybe_unused]] double dt=before ? (t-before)/1e9 : 0;
    before=t;
    j.len=0;
    j.add("{\"version\":1,\"pid\":%d,\"time_ms\":%llu,\"instance\":\"%llu\"",getpid(),t/1000000,instance);
#if ST_CPU
    cpu(j,dt);
#endif
#if ST_MEMORY
    memory(j,dt);
#endif
#if ST_LIVE_POOL
    if (st_stats && st_count) {
        j.add(",\"classes\":[");
        for (size_t i=0;i<st_count();i++) {
            st_class c;
            if (st_stats(i,&c)) break;
            j.add("%s{\"size\":%zu,\"count\":%zu,\"used\":%zu,\"peak\":%zu,\"misses\":%llu}",
                  i?",":"",c.size,c.capacity,c.used,c.peak,(U)c.misses);
        }
        j.add("]");
#if ST_TRACE
        if (st_active && st_history && st_oldest && st_recent) {
            j.add(",\"active\":[");
            size_t emitted=0;
            for (size_t i=0;i<st_count();i++) {
                st_record rows[ST_SAMPLE_LIMIT];
                size_t n=st_oldest(i,rows,ST_SAMPLE_LIMIT);
                for (size_t k=0;k<n;k++) record(j,rows[k],i,emitted++);
            }
            j.add("],\"recent\":[");
            emitted=0;
            for (size_t i=0;i<st_count();i++) {
                st_record rows[6];
                size_t n=st_recent(i,rows,6);
                for (size_t k=0;k<n;k++) record(j,rows[k],i,emitted++);
            }
            j.add("]");
        }
#endif
    }
#endif
    j.add("}");
    if (j.len>=sizeof j.buf) {j.len=0;j.add("{\"error\":\"snapshot too large\"}");}
}
#if ST_HTTP
int listener=-1;
#if ST_LIVE_POOL && ST_TRACE
Json page;
bool records(unsigned index,unsigned offset) {
    st_class c;
    if (!st_active || !st_recent || !st_stats || st_stats(index,&c) ||
        offset>=c.capacity || offset%1024!=0) return false;
    page.len=0;
    page.add("{\"pid\":%d,\"instance\":\"%llu\",\"class\":%u,\"offset\":%u,"
             "\"size\":%zu,\"capacity\":%zu,\"records\":[",
             getpid(),instance,index,offset,c.size,c.capacity);
    st_record r;
    size_t n=0;
    for (size_t i=offset;i<offset+1024 && i<c.capacity;i++)
        if (!st_active(index,i,&r)) record(page,r,index,n++);
    if (!offset) {
        st_record recent[ST_HISTORY];
        size_t count=st_recent(index,recent,ST_HISTORY);
        for (size_t i=0;i<count;i++) record(page,recent[i],index,n++);
    }
    page.add("]}");
    return page.len<sizeof page.buf;
}
#endif
void serve(int fd) {
    char buf[512]={};
    timeval timeout{0,50000};
    setsockopt(fd,SOL_SOCKET,SO_RCVTIMEO,&timeout,sizeof timeout);
    setsockopt(fd,SOL_SOCKET,SO_SNDTIMEO,&timeout,sizeof timeout);
    size_t used=0;
    while (!strstr(buf," HTTP/") && used<sizeof buf-1) {
        auto n=recv(fd,buf+used,sizeof buf-1-used,0);
        if (n<=0) return;
        used+=n;
    }
    Json *response=&snapshot;
    if (strncmp(buf,"GET /v1/stats ",14)) {
#if ST_LIVE_POOL && ST_TRACE
        unsigned index,offset;
        if (sscanf(buf,"GET /v1/records?class=%5u&offset=%9u",&index,&offset)!=2 ||
            !records(index,offset)) return;
        response=&page;
#else
        return;
#endif
    }
    int len=snprintf(buf,sizeof buf,"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
        "Content-Length: %zu\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n",response->len);
    if (send(fd,buf,len,MSG_NOSIGNAL)!=len) return;
    for (size_t pos=0;pos<response->len;) {
        auto n=send(fd,response->buf+pos,response->len-pos,MSG_NOSIGNAL);
        if (n<=0) return;
        pos+=n;
    }
}
#endif
void *worker(void *) {
#if ST_MEMORY
    st_observer=true;
#endif
    instance=now();
    pthread_setname_np(pthread_self(),"strata-probe");
    uselocale(newlocale(LC_NUMERIC_MASK,"C",nullptr));
    U next=0;
    for (;;) {
        if (now()>=next) {
            next=now()+1000000000ULL;
            sample(snapshot);
#if !ST_HTTP
            fprintf(stderr,"%s\n",snapshot.buf);
#endif
        }
        U t=now();
        if (t>=next) continue;
        int ms=int((next-t+999999)/1000000);
#if ST_HTTP
        pollfd p{listener,POLLIN,0};
        if (poll(&p,1,ms)>0) {
            int fd=accept4(listener,nullptr,nullptr,SOCK_CLOEXEC);
            if (fd>=0) {serve(fd);close(fd);}
        }
#else
        poll(nullptr,0,ms);
#endif
    }
}
__attribute__((constructor)) void start() {
#if ST_HTTP
    const char *file=getenv("STRATA_CONFIG");
    if (!file) return;
    char bind_ip[64]="127.0.0.1",line[128];
    int port=0;
    FILE *fp=fopen(file,"re");
    if (!fp) {perror("strata config");return;}
    while (fgets(line,sizeof line,fp)) {
        if (sscanf(line,"bind=%63s",bind_ip)==1) continue;
        sscanf(line,"port=%d",&port);
    }
    fclose(fp);
    sockaddr_in addr{};
    addr.sin_family=AF_INET;
    addr.sin_port=htons(port);
    if (port<1 || port>65535 || inet_pton(AF_INET,bind_ip,&addr.sin_addr)!=1) {
        fprintf(stderr,"strata: invalid bind or port\n");return;
    }
    listener=socket(AF_INET,SOCK_STREAM|SOCK_CLOEXEC,0);
    int yes=1;
    setsockopt(listener,SOL_SOCKET,SO_REUSEADDR,&yes,sizeof yes);
    if (bind(listener,(sockaddr*)&addr,sizeof addr) || listen(listener,12)) {
        perror("strata listener");close(listener);return;
    }
#endif
    pthread_t th;
    if (!pthread_create(&th,nullptr,worker,nullptr)) pthread_detach(th);
    else fprintf(stderr,"strata: probe thread failed\n");
}
}
