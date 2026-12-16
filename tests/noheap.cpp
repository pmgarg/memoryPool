// Linked with the instrumentation library. Count calls across the hot section.
#include "strata.hpp"
#include "strata_heap.h"
#include <cstring>
#include <vector>
#include <string>
#include <cassert>
#include <cstdio>
#include <cstdlib>
extern unsigned long long st_calls(unsigned);
int main(){
    void *p=std::malloc(100);
    std::free(p);
    void *q=::operator new(81);
    ::operator delete(q);
    unsigned long long before[6];
    for (int i=0;i<6;i++) {
        before[i]=st_calls(i);
        if (i<4) assert(before[i]>0);
    }
    auto initial=st_thread_heap();
    assert(initial.malloc_calls && initial.free_calls && initial.new_calls && initial.delete_calls);
    assert(!st_init());
    {
        strata::resource pool;
        std::pmr::vector<std::pmr::string> v(&pool);
        v.reserve(8);
        for (int j=0;j<10000;j++){
            v.emplace_back(128,'x');
            v.clear();
            void *block=st_alloc(1000,64);
            assert(block && !st_free(block));
        }
    }
    for(int i=0;i<6;i++) assert(st_calls(i)==before[i]);
    auto final=st_thread_heap();
    assert(!std::memcmp(&initial,&final,sizeof final));
    puts("No intercepted malloc/free/new/delete/calloc/realloc calls during 10000 PMR + C cycles");
}
