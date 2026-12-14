#ifndef TEKKEN_CAFE_GHS_PROBE_H
#define TEKKEN_CAFE_GHS_PROBE_H
#include "ppc_state.h"

typedef struct { u32 owner, depth; } CafeGhsProbe;
enum { CAFE_GHS_LOCK=1, CAFE_GHS_UNLOCK=2, CAFE_GHS_INVALID=-10, CAFE_GHS_BUSY=-11 };

/* Serial boot probe, one lock per modeled process. Not thread-safe and not a
 * scheduler: contention deliberately stops the probe instead of spinning.
 * The owner token is supplied by the host, never read from a guest argument. */
static inline int cafe_ghs_probe(CafeGhsProbe *lock, State *s, u32 operation, u32 owner) {
    if (!lock || !s || !owner || ((!lock->owner) != (!lock->depth))) return CAFE_GHS_INVALID;
    if (operation==CAFE_GHS_LOCK) {
        if (lock->owner && lock->owner!=owner) return CAFE_GHS_BUSY;
        if (lock->depth==~0u) return CAFE_GHS_INVALID;
        lock->owner=owner;
        ++lock->depth;
        return 0;
    }
    if (operation==CAFE_GHS_UNLOCK && lock->owner==owner) {
        if (!--lock->depth) lock->owner=0;
        return 0;
    }
    return CAFE_GHS_INVALID;
}
#endif
