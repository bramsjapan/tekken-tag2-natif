#ifndef CAFE_MUTEX_PROBE_H
#define CAFE_MUTEX_PROBE_H
#include "ppc_state.h"

enum { CAFE_MUTEX_BYTES=44, CAFE_MUTEX_INVALID=-14 };

/* Serial boot probe: only the common, documented initialization words.
 * This intentionally leaves the four disputed words unchanged in the model;
 * that is not a claim about their state after the real Wii U service. */
static inline int cafe_mutex_init_probe(State *s){
    if(!s||!ppc_valid_map(s))return CAFE_MUTEX_INVALID;
    const u32 m=s->r[3];
    if(!m||(m&3u)||m>0xffffffffu-(CAFE_MUTEX_BYTES-1u))return CAFE_MUTEX_INVALID;
    for(u32 i=0;i<s->region_count;++i){
        const PpcRegion *r=&s->regions[i];
        if(m<r->base)break;
        const u32 n=m-r->base;
        if(n>=r->size||r->size-n<CAFE_MUTEX_BYTES||r->permissions!=(PPC_READ|PPC_WRITE))continue;
        u8 *const o=r->bytes+n;
        ppc_store_word(o+0,0x6d557458u);
        ppc_store_word(o+4,0u);
        ppc_store_word(o+12,0u);
        ppc_store_word(o+16,0u);
        ppc_store_word(o+20,m);
        ppc_store_word(o+28,0u);
        ppc_store_word(o+32,0u);
        return 0;
    }
    return CAFE_MUTEX_INVALID;
}
#endif
