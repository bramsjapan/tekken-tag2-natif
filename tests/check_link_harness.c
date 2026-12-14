typedef unsigned int u32;
typedef struct { u32 r[32]; u32 lr; u32 cr; u32 xer; } State;
extern int guest_calls(State *s);
static int checks(void) {
    u32 x=0x12345678u;
    for (u32 j=0;j<4099;j++) {
        State s;
        for (u32 i=0;i<32;++i) s.r[i]=i+123u;
        s.lr=0x80004000u; s.cr=0x13572468u; s.xer=0x80000000u;
        if(j==0) x=0;
        else if(j==1) x=0xffffffffu;
        else if(j==2) x=0x7fffffffu;
        else x=x*1664525u+1013904223u;
        s.r[3]=x;
        if(guest_calls(&s) || s.r[3]!=x+10u || s.lr!=0x80004000u || s.r[11]!=s.lr || s.cr!=0x13572468u || s.xer!=0x80000000u) return 1;
        for(u32 i=0;i<32;i++) if(i!=3 && i!=11 && s.r[i]!=i+123u) return 2;
    }
    return 0;
}
#ifdef _WIN32
int mainCRTStartup(void){return checks();}
#else
int main(void){return checks();}
#endif
