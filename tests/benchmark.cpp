#include "strata.h"
#include <algorithm>
#include <cstdio>
#include <chrono>
#include <cassert>

using clock_type=std::chrono::steady_clock;
static long long samples[100000];
template<typename Op> void measure(const char *name,Op op) {
    for(int i=0;i<5000;i++)op();
    for(auto &ns:samples) {
        auto start=clock_type::now();
        op();
        ns=std::chrono::duration_cast<std::chrono::nanoseconds>(clock_type::now()-start).count();
    }
    std::sort(samples,samples+100000);
    printf("%s,%lld,%lld,%lld,%lld\n",name,samples[49999],samples[98999],samples[99899],samples[99999]);
}
int main() {
    assert(!st_init());
    puts("operation,p50_ns,p99_ns,p999_ns,max_ns");
    measure("clock baseline",[]{});
    measure("acquire+release 4096",[]{
        void *p=st_alloc(4096,64);
        assert(p && !st_free(p));
    });
    measure("try acquire+release 4096",[]{
        void *p=nullptr;
        assert(!st_try_alloc(4096,64,&p) && !st_try_free(p));
    });
#if ST_TRACE
    st_record rows[ST_SAMPLE_LIMIT];
    measure("empty class oldest", [&]{assert(!st_oldest(0,rows,ST_SAMPLE_LIMIT));});
    void *p[12];
    for(auto &q:p){q=st_alloc(64,64);assert(q);}
    measure("12 oldest", [&]{assert(st_oldest(0,rows,ST_SAMPLE_LIMIT)==12);});
    for(auto q:p)assert(!st_free(q));
#endif
}
