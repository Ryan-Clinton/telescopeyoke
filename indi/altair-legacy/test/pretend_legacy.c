/* A pretend legacy library: only the calls the shim uses, for the test. */
typedef int HRESULT;
typedef void (*EVENT_CB)(unsigned, void *);
static EVENT_CB cb; static void *cbctx; static int still;
int pretend_disconnect;
HRESULT Altaircam_StartPullModeWithCallback(void *h, EVENT_CB c, void *ctx)
{ (void)h; cb = c; cbctx = ctx; return 0; }
void pretend_fire(unsigned ev, int is_still) { still = is_still; cb(ev, cbctx); }
static HRESULT pull(void *d, int bits, unsigned *w, unsigned *hh, int want_still)
{
    if (pretend_disconnect) return (HRESULT)0x8001011f;
    if (still != want_still) return (HRESULT)0x8000000a; /* E_PENDING */
    ((unsigned char *)d)[0] = (unsigned char)bits;
    *w = 1280; *hh = 960; return 0;
}
HRESULT Altaircam_PullImage(void *h, void *d, int b, unsigned *w, unsigned *hh) { (void)h; return pull(d, b, w, hh, 0); }
HRESULT Altaircam_PullStillImage(void *h, void *d, int b, unsigned *w, unsigned *hh) { (void)h; return pull(d, b, w, hh, 1); }
int pretend_speed = 4, pretend_size = 0, pretend_absent = 0;
void *Altaircam_Open(const char *id) { (void)id; return pretend_absent ? 0 : (void *)0x77; }
HRESULT Altaircam_put_Speed(void *h, unsigned short v) { if (h != (void *)0x77) return -1; pretend_speed = v; return 0; }
HRESULT Altaircam_put_eSize(void *h, unsigned v) { if (h != (void *)0x77) return -1; pretend_size = (int)v; return 0; }
