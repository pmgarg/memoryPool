#ifndef STRATA_HEAP_H
#define STRATA_HEAP_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
/* Observed public calls on this thread. Link the memory-enabled probe. */
typedef struct {
    uint64_t malloc_calls, free_calls, new_calls, delete_calls, calloc_calls, realloc_calls;
} st_heap_counts;
st_heap_counts st_thread_heap(void);
#ifdef __cplusplus
}
#endif
#endif
