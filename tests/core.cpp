#include "strata.hpp"
#include <cassert>
#include <cerrno>
#include <vector>
#include <string>
#include <thread>
#include <cstdio>
int main(){
    assert(!st_alloc(8,8));
    assert(!st_init() && st_init()==EALREADY);
    assert(!st_alloc(4,3) && !st_alloc(64,128) && !st_alloc(65537,1));
    uint64_t id,next;
    void *p=st_acquire(8,8,42,&id);
    assert(p && id && uintptr_t(p)%64==0);
    st_record rec;
    assert(!st_active(0,0,&rec) && rec.tag==42 && rec.id==id);
    assert(st_free((char*)p+1)==EINVAL && st_free(&rec)==EINVAL);
    assert(!st_release(p,id) && st_free(p)==EALREADY);
    assert(!st_history(0,0,&rec) && rec.freed_ns>=rec.born_ns);
    assert(st_acquire(8,8,1,&next)==p && st_release(p,id)==ESTALE && !st_release(p,next));
    void *all[512];
    for(auto &q:all) {q=st_alloc(64,64);assert(q);}
    strata::resource r;
    bool failed=false;
    try {std::pmr::vector<int> v(&r);v.reserve(8);}
    catch(const std::bad_alloc&){failed=true;}
    st_class stats;
    assert(failed && !st_stats(0,&stats) && stats.peak==512 && stats.misses==1);
    for(auto q:all) assert(!st_free(q));
    {
        std::pmr::vector<std::pmr::string> strings(&r);
        strings.reserve(8);
        strings.emplace_back(120,'x');
        assert(strings[0].get_allocator().resource()==&r);
        assert(!st_stats(1,&stats) && stats.used==1);
    }
    std::thread workers[6];
    for(auto &w:workers) w=std::thread([]{
        for(int i=0;i<20000;i++) {
            void *q=st_alloc(200,16);
            assert(q && !st_free(q));
        }
    });
    for(auto &w:workers) w.join();
    for(size_t i=0;i<st_count();i++) assert(!st_stats(i,&stats) && !stats.used);
    puts("Exhaustion, trace, PMR and 120000 concurrent cycles OK");
}
