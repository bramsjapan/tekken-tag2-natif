typedef unsigned int u32;
typedef unsigned char u8;
extern int guest(u32 *r, const u8 *mem, u32 size);
static int checks(void) {
    u32 r[32] = {0};
    const u8 mem[] = {0, 0, 0, 0, 0x01, 0x02, 0x03, 0x04};
    r[0] = 123; r[3] = 4;
    if (guest(r, mem, 8) != 0 || r[3] != 0x01020302u) return 1;
    r[3] = 5;
    if (guest(r, mem, 8) != -1) return 2;
    r[3] = 8;
    if (guest(r, mem, 8) != -1) return 3;
    r[3] = 4;
    if (guest(r, mem, 3) != -1) return 4;
    r[3] = 0xffffffffu;
    if (guest(r, mem, 8) != -1) return 5;
    return 0;
}
#ifdef _WIN32
int mainCRTStartup(void) { return checks(); }
#else
int main(void) { return checks(); }
#endif

