#ifndef TEKKEN_PROTO_PPC_STATE_H
#define TEKKEN_PROTO_PPC_STATE_H
typedef unsigned int u32;
typedef unsigned char u8;
_Static_assert(sizeof(u32) == 4 && (u8)256u == 0, "32-bit words and 8-bit bytes required");
typedef struct {
    u32 r[32], lr, cr, xer;
    u8 *mem;
    u32 mem_base, mem_size;
} State;

static inline u8 *ppc_word(State *s, u32 addr) {
    if (!s->mem || s->mem_size < 4u || (addr & 3u) ||
        s->mem_size - 1u > 0xffffffffu - s->mem_base || addr < s->mem_base)
        return (u8 *)0;
    u32 off = addr - s->mem_base;
    return off <= s->mem_size - 4u ? s->mem + off : (u8 *)0;
}
static inline u32 ppc_load_word(const u8 *p) {
    return ((u32)p[0] << 24) | ((u32)p[1] << 16) | ((u32)p[2] << 8) | p[3];
}
static inline void ppc_store_word(u8 *p, u32 value) {
    p[0]=(u8)(value>>24); p[1]=(u8)(value>>16); p[2]=(u8)(value>>8); p[3]=(u8)value;
}
#endif
