#ifndef CAFE_HEAP_PROBE_H
#define CAFE_HEAP_PROBE_H
#include "ppc_state.h"

enum { CAFE_HEAP_SLOTS=32, CAFE_HEAP_INVALID=-13 };
typedef struct { u32 start, size; } CafeHeapRange;
typedef struct { u32 base, size; CafeHeapRange blocks[CAFE_HEAP_SLOTS]; } CafeHeapProbe;

/* Serial guest arena for boot probes only. The entire arena must be backed by
 * one read/write guest region. This is not a Wii U heap implementation. */
static inline int cafe_heap_valid(const CafeHeapProbe *h,const State *s){
    if(!h||!s||!h->base||!h->size||!ppc_valid_map(s))return 0;
    unsigned long long end=(unsigned long long)h->base+h->size;
    if(end>0x100000000ull)return 0;
    int mapped=0;
    for(u32 i=0;i<s->region_count;++i){
        const PpcRegion *r=&s->regions[i];
        if(r->base<=h->base && (unsigned long long)r->base+r->size>=end &&
           r->permissions==(PPC_READ|PPC_WRITE)) mapped=1;
    }
    if(!mapped)return 0;
    for(u32 i=0;i<CAFE_HEAP_SLOTS;++i){
        const CafeHeapRange a=h->blocks[i];
        unsigned long long aend=(unsigned long long)a.start+a.size;
        if(!a.size){if(a.start)return 0;continue;}
        if(a.start<h->base||aend>end)return 0;
        for(u32 j=0;j<i;++j){
            const CafeHeapRange b=h->blocks[j];
            if(b.size && a.start<(unsigned long long)b.start+b.size && b.start<aend)return 0;
        }
    }
    return 1;
}

static inline int cafe_heap_alloc(CafeHeapProbe *h,State *s){
    if(!cafe_heap_valid(h,s))return CAFE_HEAP_INVALID;
    const u32 n=s->r[3],alignment=s->r[4];
    if(!n||!alignment||alignment>=0x80000000u||(alignment&(alignment-1u)))return CAFE_HEAP_INVALID;
    const unsigned long long end=(unsigned long long)h->base+h->size, mask=alignment-1u;
    u32 slot=CAFE_HEAP_SLOTS;
    for(u32 i=0;i<CAFE_HEAP_SLOTS;++i)if(!h->blocks[i].size){slot=i;break;}
    unsigned long long next=h->base;
    if(slot<CAFE_HEAP_SLOTS)for(u32 tries=0;tries<=CAFE_HEAP_SLOTS;++tries){
        unsigned long long start=(next+mask)&~mask;
        if(start+n>end)break;
        next=start;
        for(u32 i=0;i<CAFE_HEAP_SLOTS;++i){
            const CafeHeapRange b=h->blocks[i];
            unsigned long long bend=(unsigned long long)b.start+b.size;
            if(b.size&&start<bend&&b.start<start+n&&bend>next)next=bend;
        }
        if(next==start){
            h->blocks[slot]=(CafeHeapRange){(u32)start,n};
            s->r[3]=(u32)start;
            return 0;
        }
    }
    s->r[3]=0; /* only resource exhaustion, not a bad binding or argument */
    return 0;
}
static inline int cafe_heap_free(CafeHeapProbe *h,State *s){
    if(!cafe_heap_valid(h,s)||!s->r[3])return CAFE_HEAP_INVALID;
    for(u32 i=0;i<CAFE_HEAP_SLOTS;++i)
        if(h->blocks[i].size&&h->blocks[i].start==s->r[3]){
            h->blocks[i]=(CafeHeapRange){0};
            return 0;
        }
    return CAFE_HEAP_INVALID;
}
#endif
