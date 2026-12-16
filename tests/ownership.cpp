#include "strata.hpp"
#include <vector>
#include <random>
#include <deque>
#include <cassert>
#include <cerrno>
#include <cstdio>
#include <pthread.h>
static bool simulate_busy=false;
extern "C" int __real_pthread_mutex_trylock(pthread_mutex_t *);
extern "C" int __wrap_pthread_mutex_trylock(pthread_mutex_t *m){
    return simulate_busy?EBUSY:__real_pthread_mutex_trylock(m);
}
int main(){
    void *p=nullptr;
    assert(st_try_alloc(1,1,&p)==EAGAIN);
    assert(!st_init());
    assert(st_try_alloc(1,0,&p)==EINVAL);
    assert(st_try_alloc(65537,1,&p)==E2BIG);
    assert(!st_try_alloc(1,1,&p) && p);
    simulate_busy=true;
    assert(st_try_free(p)==EBUSY);
    void *q=p;
    assert(st_try_alloc(1,1,&q)==EBUSY && !q);
    simulate_busy=false;
    assert(!st_try_free(p) && st_try_free(p)==EALREADY);
    st_record sample[ST_SAMPLE_LIMIT],history[ST_HISTORY];
    {
        strata::resource r(937);
        std::pmr::vector<float> v(&r);
        v.resize(5);
        assert(st_oldest(0,sample,12)==1 && sample[0].tag==937);
    }
    struct held {void *p; uint64_t id;};
    std::vector<held> busy;
    std::deque<uint64_t> recent;
    std::mt19937 random(1729);
    for(int step=0;step<100000;step++){
        if(busy.empty() || (busy.size()<32 && random()%2)){
            held x{};
            x.p=st_acquire(65536,64,step,&x.id);
            assert(x.p);
            busy.push_back(x);
            if (busy.size()==32)assert(st_try_alloc(65536,64,&q)==ENOSPC && !q);
        } else {
            auto n=random()%busy.size();
            auto x=busy[n];
            assert(!st_release(x.p,x.id));
            recent.push_front(x.id);
            if(recent.size()>ST_HISTORY)recent.pop_back();
            busy.erase(busy.begin()+n);
        }
        size_t got=st_oldest(5,sample,50);
        assert(got==std::min<size_t>(busy.size(),ST_SAMPLE_LIMIT));
        for(size_t k=0;k<got;k++) assert(sample[k].id==busy[k].id);
        if(step%97==0){
            size_t n=st_recent(5,history,ST_HISTORY);
            assert(n==recent.size());
            for(size_t k=0;k<n;k++)assert(history[k].id==recent[k]);
        }
    }
    for(auto x:busy) assert(!st_release(x.p,x.id));
    assert(!st_oldest(5,sample,12));
    puts("100000 randomized operations, history wrap, EBUSY, PMR ownership OK");
}
