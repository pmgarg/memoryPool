#define _POSIX_C_SOURCE 200809L
#include "strata.h"
#include <pthread.h>
#include <errno.h>
#include <stdatomic.h>
#include <time.h>
#include <string.h>

typedef struct {
    uint32_t next;
    // UINT32_MAX denotes a free slot. Busy slots form a circular list in trace builds.
    uint32_t prev;
#if ST_TRACE
    st_record record;
#endif
} slot;
typedef struct {
    pthread_mutex_t lock;
    unsigned char *base;
    slot *slots;
    st_class info;
    uint32_t head;
#if ST_TRACE
    uint32_t oldest;
    st_record history[ST_HISTORY];
    size_t cursor, saved;
#endif
} slab;
#define STORAGE(i,b,n) \
    _Static_assert((b)%ST_ALIGNMENT==0 && (b)>0 && (n)>0 && (n)<UINT32_MAX,"invalid class"); \
    _Alignas(ST_ALIGNMENT) static unsigned char arena##i[(size_t)(b)*(n)]; \
    static slot slots##i[n];
ST_CLASSES(STORAGE)
#define CLASS(i,b,n) { .lock=PTHREAD_MUTEX_INITIALIZER, .base=arena##i, \
                        .slots=slots##i, .info={.size=b,.capacity=n} },
static slab classes[]={ST_CLASSES(CLASS)};
static atomic_int ready;
size_t st_count(void) { return sizeof classes / sizeof *classes; }

int st_init(void) {
    int expected=0;
    if (!atomic_compare_exchange_strong(&ready,&expected,1)) return EALREADY;
    for (size_t i=0;i<st_count();i++) {
        slab *s=&classes[i];
        if (i && classes[i-1].info.size>=s->info.size) {
            atomic_store(&ready,0);
            return EINVAL;
        }
        memset(s->base,0,s->info.capacity*s->info.size);
        for (size_t j=0;j<s->info.capacity;j++) {
            s->slots[j].next=j+1;
            s->slots[j].prev=UINT32_MAX;
        }
    }
    atomic_store(&ready,2);
    return 0;
}

#if ST_TRACE
static _Atomic uint64_t sequence;
static uint64_t stamp(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC,&t);
    return (uint64_t)t.tv_sec*1000000000u+t.tv_nsec;
}
#endif

static int take_block(size_t bytes,size_t alignment,void **out,int try_only,
                      uint32_t tag,uint64_t *id) {
    if (!out) return EINVAL;
    *out=NULL;
    if (id) *id=0;
    if (atomic_load(&ready)!=2) return EAGAIN;
    if (!alignment || alignment>ST_ALIGNMENT || (alignment & (alignment-1))) return EINVAL;
    for (size_t i=0;i<st_count();i++) {
        slab *s=&classes[i];
        if (s->info.size<bytes) continue;
        int rc=try_only ? pthread_mutex_trylock(&s->lock) : pthread_mutex_lock(&s->lock);
        if (rc) return rc;
        uint32_t j=s->head;
        if (j>=s->info.capacity) {
            s->info.misses++;
            pthread_mutex_unlock(&s->lock);
            return ENOSPC;
        }
        slot *p=s->slots+j;
        s->head=p->next;
#if ST_TRACE
        if (!s->info.used) {
            s->oldest=j;
            p->prev=p->next=j;
        } else {
            slot *first=&s->slots[s->oldest];
            p->prev=first->prev;
            p->next=s->oldest;
            s->slots[p->prev].next=j;
            first->prev=j;
        }
        p->record=(st_record){atomic_fetch_add_explicit(&sequence,1,memory_order_relaxed)+1,
                              stamp(),0,bytes,j,tag};
        if (id) *id=p->record.id;
#else
        (void)tag;
        p->prev=j;
#endif
        if (++s->info.used>s->info.peak) s->info.peak=s->info.used;
        *out=s->base+j*s->info.size;
        pthread_mutex_unlock(&s->lock);
        return 0;
    }
    return E2BIG;
}
#if ST_TRACE
void *st_acquire(size_t bytes,size_t alignment,uint32_t tag,uint64_t *id) {
    void *out;
    take_block(bytes,alignment,&out,0,tag,id);
    return out;
}
#endif
void *st_alloc(size_t bytes,size_t alignment) {
    void *out;
    take_block(bytes,alignment,&out,0,0,NULL);
    return out;
}
int st_try_alloc(size_t bytes,size_t alignment,void **out) {
    return take_block(bytes,alignment,out,1,0,NULL);
}
static int release(void *ptr,uint64_t id,int try_only) {
    if (!ptr) return 0;
    if (atomic_load(&ready)!=2) return EINVAL;
    for (size_t i=0;i<st_count();i++) {
        slab *s=&classes[i];
        uintptr_t off=(uintptr_t)ptr-(uintptr_t)s->base;
        if (off>=s->info.size*s->info.capacity) continue;
        if (off%s->info.size) return EINVAL;
        uint32_t j=off/s->info.size;
        int rc=try_only ? pthread_mutex_trylock(&s->lock) : pthread_mutex_lock(&s->lock);
        if (rc) return rc;
        slot *p=&s->slots[j];
        int result=0;
        if (p->prev==UINT32_MAX) result=EALREADY;
#if ST_TRACE
        else if (id && p->record.id!=id) result=ESTALE;
#else
        (void)id;
#endif
        if (!result) {
#if ST_TRACE
            s->slots[p->next].prev=p->prev;
            s->slots[p->prev].next=p->next;
            if (j==s->oldest) s->oldest=p->next;
            p->record.freed_ns=stamp();
            s->history[s->cursor]=p->record;
            s->cursor=(s->cursor+1)%ST_HISTORY;
            if (s->saved<ST_HISTORY) ++s->saved;
#endif
            p->prev=UINT32_MAX;
            p->next=s->head;
            s->head=j;
            --s->info.used;
        }
        pthread_mutex_unlock(&s->lock);
        return result;
    }
    return EINVAL;
}
int st_free(void *ptr) { return release(ptr,0,0); }
int st_try_free(void *ptr) { return release(ptr,0,1); }
int st_stats(size_t i,st_class *out) {
    if (!out || i>=st_count() || atomic_load(&ready)!=2) return EINVAL;
    slab *s=&classes[i];
    pthread_mutex_lock(&s->lock);
    *out=s->info;
    pthread_mutex_unlock(&s->lock);
    return 0;
}
#if ST_TRACE
int st_release(void *ptr,uint64_t id) { return id ? release(ptr,id,0) : EINVAL; }
int st_active(size_t i,size_t j,st_record *out) {
    if (!out || i>=st_count() || atomic_load(&ready)!=2 || j>=classes[i].info.capacity)
        return EINVAL;
    slab *s=&classes[i];
    pthread_mutex_lock(&s->lock);
    int rc=s->slots[j].prev!=UINT32_MAX ? 0 : ENOENT;
    if (!rc) *out=s->slots[j].record;
    pthread_mutex_unlock(&s->lock);
    return rc;
}
int st_history(size_t i,size_t age,st_record *out) {
    if (!out || i>=st_count() || atomic_load(&ready)!=2) return EINVAL;
    slab *s=&classes[i];
    pthread_mutex_lock(&s->lock);
    int rc=age<s->saved ? 0 : ENOENT;
    if (!rc) *out=s->history[(s->cursor+ST_HISTORY-1-age)%ST_HISTORY];
    pthread_mutex_unlock(&s->lock);
    return rc;
}
size_t st_oldest(size_t i,st_record *out,size_t limit) {
    if (!out || i>=st_count() || atomic_load(&ready)!=2) return 0;
    slab *s=&classes[i];
    if (limit>ST_SAMPLE_LIMIT) limit=ST_SAMPLE_LIMIT;
    pthread_mutex_lock(&s->lock);
    if (limit>s->info.used) limit=s->info.used;
    uint32_t j=s->oldest;
    for (size_t n=0;n<limit;n++) {
        out[n]=s->slots[j].record;
        j=s->slots[j].next;
    }
    pthread_mutex_unlock(&s->lock);
    return limit;
}
size_t st_recent(size_t i,st_record *out,size_t limit) {
    if (!out || i>=st_count() || atomic_load(&ready)!=2) return 0;
    slab *s=&classes[i];
    pthread_mutex_lock(&s->lock);
    if (limit>s->saved) limit=s->saved;
    for (size_t n=0;n<limit;n++)
        out[n]=s->history[(s->cursor+ST_HISTORY-1-n)%ST_HISTORY];
    pthread_mutex_unlock(&s->lock);
    return limit;
}
#endif
