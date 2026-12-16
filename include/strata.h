#ifndef STRATA_H
#define STRATA_H
#include <stdint.h>
#include <stddef.h>
#include "strata_config.h"
#ifdef __cplusplus
extern "C" {
#endif
/* Call once at startup, before workers. No reset of a live pool. */
int st_init(void);
void *st_alloc(size_t bytes, size_t alignment);
int st_free(void *ptr);
/* Single lock attempt. EBUSY leaves ownership unchanged. No retry loop.
 * Allocation returns EAGAIN before init, EINVAL for alignment, E2BIG for
 * oversize, ENOSPC for a full class. On error *out is NULL. */
int st_try_alloc(size_t bytes, size_t alignment, void **out);
int st_try_free(void *ptr);
typedef struct {
    size_t size, capacity, used, peak;
    uint64_t misses;
} st_class;
size_t st_count(void);
int st_stats(size_t index, st_class *out);
#if ST_TRACE
typedef struct {
    uint64_t id, born_ns, freed_ns;
    size_t requested, slot;
    uint32_t tag;
} st_record;
void *st_acquire(size_t bytes, size_t alignment, uint32_t tag, uint64_t *id);
int st_release(void *ptr, uint64_t id);
/* Read one slot under lock. ENOENT if free. History is newest first. */
int st_active(size_t index, size_t slot, st_record *out);
int st_history(size_t index, size_t age, st_record *out);
/* Bounded, per-class snapshots. Return the number of copied records.
 * Oldest outstanding first, most recent release first, respectively. */
#define ST_SAMPLE_LIMIT 12
size_t st_oldest(size_t index, st_record *out, size_t limit);
size_t st_recent(size_t index, st_record *out, size_t limit);
#endif
#ifdef __cplusplus
}
#endif
#endif
