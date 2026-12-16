// glibc-only interposition. Bypass public malloc from new to avoid double counting.
#include "strata_heap.h"
#include <atomic>
#include <cstdlib>
#include <new>
#include <cerrno>
extern "C" {
void *__libc_malloc(size_t) noexcept;
void *__libc_calloc(size_t,size_t) noexcept;
void *__libc_realloc(void *,size_t) noexcept;
void *__libc_memalign(size_t,size_t) noexcept;
void __libc_free(void *) noexcept;
}
static std::atomic<unsigned long long> calls[6]{};
thread_local bool st_observer=false;
static thread_local uint64_t local_calls[6];
extern "C" st_heap_counts st_thread_heap(void) {
    return {local_calls[0],local_calls[1],local_calls[2],local_calls[3],local_calls[4],local_calls[5]};
}
static inline void hit(unsigned i) noexcept {
    if (!st_observer) {
        ++local_calls[i];
        calls[i].fetch_add(1,std::memory_order_relaxed);
    }
}
unsigned long long st_calls(unsigned i) {return calls[i].load(std::memory_order_relaxed);}
extern "C" void *malloc(size_t n) noexcept {hit(0);return __libc_malloc(n);}
extern "C" void free(void *p) noexcept {hit(1);__libc_free(p);}
extern "C" void *calloc(size_t n,size_t m) noexcept {hit(4);return __libc_calloc(n,m);}
extern "C" void *realloc(void *p,size_t n) noexcept {hit(5);return __libc_realloc(p,n);}
static void *create(size_t n,size_t a=0) {
    hit(2);
    for (;;) {
        void *p=a ? __libc_memalign(a,n?n:1) : __libc_malloc(n?n:1);
        if (p) return p;
        auto handler=std::get_new_handler();
        if (!handler) throw std::bad_alloc{};
        handler();
    }
}
void *operator new(size_t n){return create(n);}
void *operator new[](size_t n){return create(n);}
void *operator new(size_t n,std::align_val_t a){return create(n,size_t(a));}
void *operator new[](size_t n,std::align_val_t a){return create(n,size_t(a));}
#define RELEASE(args) void operator delete args noexcept {hit(3);__libc_free(p);} \
                      void operator delete[] args noexcept {hit(3);__libc_free(p);}
RELEASE((void *p))
RELEASE((void *p,size_t))
RELEASE((void *p,std::align_val_t))
RELEASE((void *p,size_t,std::align_val_t))
