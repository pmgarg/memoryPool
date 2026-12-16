// Demonstration traffic only. Native threads exercise the real pool and libc.
#include "strata.hpp"
#include <cmath>
#include <cstdlib>
#include <cstring>
#include <vector>
#include <thread>
#include <chrono>
#include <pthread.h>
using namespace std::chrono;
static void compute(int mode) {
    pthread_setname_np(pthread_self(),"sample-worker");
    volatile double acc=0;
    for (int t=0;;t++) {
        auto start=steady_clock::now();
        auto end=start+microseconds(1100+mode*460+int(550*std::sin(t*0.004+mode)+260*std::sin(t*0.011)+180*std::cos(t*0.017+mode)));
        while (steady_clock::now()<end) acc+=0.01;
        std::this_thread::sleep_until(start+milliseconds(10));
    }
}
static void traffic(int mode) {
    pthread_setname_np(pthread_self(),"frame-queue");
    for (unsigned t=0;;t++) {
        for (unsigned j=0;j<9+mode*3+unsigned(5+4*std::sin(t*0.012+mode)+std::cos(t*0.034));j++) {
            void *p=std::malloc(320+j);
            void *q=::operator new(1024+j);
            std::free(p);
            ::operator delete(q);
        }
        std::this_thread::sleep_for(milliseconds(25));
    }
}
int main(int argc,char **argv) {
    int mode=argc>1 ? std::atoi(argv[1])%4 : 0;
    if (st_init()) return 2;
    pthread_setname_np(pthread_self(),"pool-driver");
    std::thread(compute,mode).detach();
    std::thread(traffic,mode).detach();
    strata::resource resource;
    std::pmr::vector<float> samples(&resource);
    samples.resize(1024);
    void *blocks[6][512]{};
    size_t held[6]{};
    for (unsigned t=0;;t++) {
        for (size_t i=0;i<st_count() && i<6;i++) {
            st_class c;
            st_stats(i,&c);
            double load=0.37+mode*0.044+0.18*std::sin(t*0.13+i*1.13+mode)
                        +0.13*std::cos(t*0.051+i+mode);
            size_t target=std::min<size_t>(512,c.capacity*load);
            while (held[i]>target) st_free(blocks[i][--held[i]]);
            while (held[i]<target) {
                void *p=st_acquire(c.size-c.size/8,ST_ALIGNMENT,100+mode*10+i,nullptr);
                if (!p) break;
                blocks[i][held[i]++]=p;
            }
        }
        std::this_thread::sleep_for(milliseconds(340));
    }
}
