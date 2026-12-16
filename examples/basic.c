#include "strata.h"
#include <stdio.h>
int main(void) {
    if (st_init()) return 1;
    void *frame=st_alloc(32,16);
    if (!frame) return 2;
    if (st_free(frame)) return 3;
    puts("C pool OK");
    return 0;
}
