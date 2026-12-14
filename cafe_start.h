#ifndef CAFE_START_H
#define CAFE_START_H
#include "ppc_state.h"
enum { CAFE_CURRENT_THREAD=1u, CAFE_DEBUGGER_INITIALIZED=2u };
/* Deliberate host-mode semantics for the earliest boot probe only. */
static inline int cafe_boot_import(State *s, u32 id, u32 guest_thread) {
    if (id==CAFE_CURRENT_THREAD) {
        if (!guest_thread || !ppc_word(s,guest_thread,PPC_READ)) return -5;
        s->r[3]=guest_thread;
        return 0;
    }
    if (id==CAFE_DEBUGGER_INITIALIZED) {
        s->r[3]=0; /* debug services intentionally unavailable in this host mode */
        return 0;
    }
    return -6;
}
#endif
