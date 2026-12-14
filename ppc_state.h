#ifndef TEKKEN_PROTO_PPC_STATE_H
#define TEKKEN_PROTO_PPC_STATE_H
typedef unsigned int u32;
typedef unsigned char u8;
typedef unsigned long long u64;
_Static_assert(sizeof(u32) == 4 && sizeof(u64) == 8 && (u8)256u == 0, "32-bit words, 64-bit FPRs and 8-bit bytes required");
enum { PPC_READ=1u, PPC_WRITE=2u, PPC_MAX_REGIONS=32u };
typedef struct {
    u8 *bytes;
    u32 base, size, permissions;
} PpcRegion;
typedef struct {
    u32 r[32], lr, cr, xer, ctr, loop_budget;
    u8 *mem;  /* fallback for single-region test fixtures */
    u32 mem_base, mem_size;
    const PpcRegion *regions;
    u32 region_count;
    u64 fpr[32]; /* Opaque guest bit patterns, not native double values. */
} State;

static inline int ppc_valid_map(const State *s) {
    if (s->region_count > PPC_MAX_REGIONS || (s->region_count && !s->regions)) return 0;
    for (u32 i=0; i<s->region_count; ++i) {
        const PpcRegion *r = s->regions+i;
        if (!r->bytes || !r->size || r->size-1u > 0xffffffffu-r->base ||
            !r->permissions || (r->permissions & ~(PPC_READ|PPC_WRITE))) return 0;
        if (i) {
            const PpcRegion *prev = r-1;
            if (r->base < prev->base || r->base-prev->base < prev->size) return 0;
        }
    }
    return 1;
}
static inline u8 *ppc_word(const State *s, u32 addr, u32 access) {
    if (addr & 3u) return (u8 *)0;
    if (s->region_count) {
        for (u32 i=0; i<s->region_count; ++i) {
            const PpcRegion *r=s->regions+i;
            if (addr < r->base) break;
            u32 off=addr-r->base;
            if (off >= r->size) continue;
            if (!(r->permissions & access) || r->size-off < 4u) return (u8 *)0;
            return r->bytes+off;
        }
        return (u8 *)0;
    }
    if (!s->mem || s->mem_size < 4u ||
        s->mem_size - 1u > 0xffffffffu - s->mem_base || addr < s->mem_base)
        return (u8 *)0;
    u32 off = addr - s->mem_base;
    return off <= s->mem_size - 4u ? s->mem + off : (u8 *)0;
}
static inline u8 *ppc_byte(const State *s, u32 addr, u32 access) {
    if (s->region_count) {
        for (u32 i=0; i<s->region_count; ++i) {
            const PpcRegion *r=s->regions+i;
            if (addr < r->base) break;
            const u32 off=addr-r->base;
            if (off < r->size)
                return (r->permissions & access) ? r->bytes+off : (u8 *)0;
        }
        return (u8 *)0;
    }
    if (!s->mem || !s->mem_size || s->mem_size - 1u > 0xffffffffu - s->mem_base ||
        addr < s->mem_base || addr - s->mem_base >= s->mem_size) return (u8 *)0;
    return s->mem+(addr-s->mem_base);
}
static inline u32 ppc_load_word(const u8 *p) {
    return ((u32)p[0] << 24) | ((u32)p[1] << 16) | ((u32)p[2] << 8) | p[3];
}
static inline void ppc_store_word(u8 *p, u32 value) {
    p[0]=(u8)(value>>24); p[1]=(u8)(value>>16); p[2]=(u8)(value>>8); p[3]=(u8)value;
}
#endif
