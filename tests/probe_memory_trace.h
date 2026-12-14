/* Test-only, one serial trace per translation unit. Include immediately before
 * the generated C, then #undef ppc_word and #undef ppc_byte before the harness.
 * These are address checks, not proof that a transfer committed. */
#ifndef TESTS_PROBE_MEMORY_TRACE_H
#define TESTS_PROBE_MEMORY_TRACE_H
#include "ppc_state.h"

typedef struct {
    u32 address, width, access;
    int granted;
} ProbeRequest;

enum { PROBE_TRACE_CAPACITY = 64 };
typedef struct {
    ProbeRequest requests[PROBE_TRACE_CAPACITY];
    unsigned count;
    int overflow;
} ProbeMemoryTrace;

static ProbeMemoryTrace probe_trace;

static inline void probe_trace_reset(void) {
    probe_trace = (ProbeMemoryTrace){0};
}

static inline u8 *probe_trace_check(const State *s, u32 address, u32 access, u32 width) {
    u8 *p = width == 1 ? ppc_byte(s, address, access) : ppc_word(s, address, access);
    if (probe_trace.count < PROBE_TRACE_CAPACITY) {
        probe_trace.requests[probe_trace.count++] =
            (ProbeRequest){address, width, access, p != 0};
    } else {
        probe_trace.overflow = 1;
    }
    return p;
}

#define ppc_word(s, a, mode) probe_trace_check((s), (a), (mode), 4u)
#define ppc_byte(s, a, mode) probe_trace_check((s), (a), (mode), 1u)
#endif
