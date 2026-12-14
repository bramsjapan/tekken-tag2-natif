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

/* Test-only oracle. It checks both the previously observed state and the
 * advertised transition, so a reset or an omitted event cannot count as success. */
typedef struct { u32 operation, actor, owner_after, depth_after; } CafeGhsEdge;
typedef struct { const CafeGhsEdge *edges; u32 count, next; int failed; } CafeGhsTrace;
enum { CAFE_GHS_BAD_TRACE=-12 };
static inline int cafe_ghs_trace_call(CafeGhsTrace *t, CafeGhsProbe *lock, State *s,
                                      u32 operation, u32 owner) {
    if (!t) return CAFE_GHS_BAD_TRACE;
    if (t->failed || !lock || !t->edges || t->next>=t->count) goto mismatch;
    const CafeGhsEdge *expected=t->edges+t->next;
    const CafeGhsEdge *previous=t->next?expected-1:0;
    if (lock->owner!=(previous?previous->owner_after:0u) ||
        lock->depth!=(previous?previous->depth_after:0u) ||
        operation!=expected->operation || owner!=expected->actor) goto mismatch;
    if (cafe_ghs_probe(lock,s,operation,owner) || lock->owner!=expected->owner_after ||
        lock->depth!=expected->depth_after) goto mismatch;
    ++t->next;
    return 0;
mismatch:
    t->failed=1;
    return CAFE_GHS_BAD_TRACE;
}
static inline int cafe_ghs_trace_done(const CafeGhsTrace *t, const CafeGhsProbe *lock) {
    return t && lock && !t->failed && t->next==t->count && !lock->owner && !lock->depth
           ? 0 : CAFE_GHS_BAD_TRACE;
}
#endif
