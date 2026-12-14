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
/* Narrow boot model: one running actor, no waiters, and at most one
 * distinct held OSMutex. This is not a Cafe scheduler or cancellation model.
 * Unsupported state is rejected before writes to either guest object. */
static inline u8 *cafe_mutex_span(const State *s,u32 addr,u32 size){
    if(!addr||(addr&3u)||addr>0xffffffffu-(size-1u))return (u8 *)0;
    for(u32 i=0;i<s->region_count;++i){
        const PpcRegion *r=&s->regions[i];
        if(addr<r->base)break;
        const u32 n=addr-r->base;
        if(n<r->size&&size<=r->size-n&&r->permissions==(PPC_READ|PPC_WRITE))return r->bytes+n;
    }
    return (u8 *)0;
}

static inline int cafe_mutex_pair_probe(State *s,u32 thread,int acquire){
    enum { HELD_QUEUE=0x37c };
    if(!s||!ppc_valid_map(s)||!thread||thread>0xffffffffu-(HELD_QUEUE+7u))return CAFE_MUTEX_INVALID;
    const u32 m=s->r[3], q=thread+HELD_QUEUE;
    if((m<=q&&q-m<CAFE_MUTEX_BYTES)||(q<m&&m-q<8u))return CAFE_MUTEX_INVALID;
    u8 *const o=cafe_mutex_span(s,m,CAFE_MUTEX_BYTES), *const held=cafe_mutex_span(s,q,8u);
    if(!o||!held||ppc_load_word(o)!=0x6d557458u||ppc_load_word(o+20)!=m||
       ppc_load_word(o+12)||ppc_load_word(o+16))return CAFE_MUTEX_INVALID;
    const u32 owner=ppc_load_word(o+28), count=ppc_load_word(o+32);
    if(!owner){
        if(!acquire||count||ppc_load_word(held)||ppc_load_word(held+4))return CAFE_MUTEX_INVALID;
        ppc_store_word(o+28,thread);
        ppc_store_word(o+32,1u);
        ppc_store_word(o+36,0);
        ppc_store_word(o+40,0);
        ppc_store_word(held,m);
        ppc_store_word(held+4,m);
        return 0;
    }
    if(owner!=thread||!count||count>0x7fffffffu||ppc_load_word(held)!=m||
       ppc_load_word(held+4)!=m||ppc_load_word(o+36)||ppc_load_word(o+40)||
       (acquire&&count==0x7fffffffu))return CAFE_MUTEX_INVALID;
    const u32 after=acquire?count+1u:count-1u;
    ppc_store_word(o+32,after);
    if(!after){
        ppc_store_word(o+28,0);
        ppc_store_word(held,0);
        ppc_store_word(held+4,0);
    }
    return 0;
}
#endif
