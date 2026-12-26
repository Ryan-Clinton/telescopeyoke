/* Calls the shim as INDI 1.9.9's indi_toupbase.cpp does, and checks the answers. */
#include <stdio.h>
#include <string.h>
#include <unistd.h>
typedef int HRESULT;
typedef struct { unsigned width, height, flag, seq; unsigned long long timestamp; } Info;
typedef void (*EVENT_CB)(unsigned, void *);
typedef void (*DATA_CB)(const void *, const Info *, int, void *);
HRESULT Altaircam_StartPushModeV3(void *, DATA_CB, void *, EVENT_CB, void *);
HRESULT Altaircam_PullImageV2(void *, void *, int, Info *);
HRESULT Altaircam_PullStillImageV2(void *, void *, int, Info *);
HRESULT Altaircam_AwbOnce(void *, void *, void *);
HRESULT Altaircam_AbbOnce(void *, void *, void *);
void pretend_fire(unsigned, int);
void *Altaircam_Open(const char *);
HRESULT Altaircam_put_Option(void *, unsigned, int);
HRESULT Altaircam_put_ExpoTime(void *, unsigned);
HRESULT Altaircam_Trigger(void *, unsigned short);
extern unsigned pretend_expo;
extern int pretend_trigger, pretend_other, pretend_pulls, pretend_disconnect, pretend_speed, pretend_size, pretend_absent;
static int fails, data_calls; static unsigned last_event; static Info got; static HRESULT got_rc;
static unsigned char buf[16];
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); fails++; } } while (0)
static void data(const void *d, const Info *i, int s, void *c) { (void)d; (void)i; (void)s; (void)c; data_calls++; }
static void event(unsigned ev, void *ctx)
{
    CHECK(ctx == (void *)0x1234);
    last_event = ev;
    memset(&got, 0xff, sizeof got);
    if (ev == 0x0004) got_rc = Altaircam_PullImageV2(0, buf, 16, &got);
    if (ev == 0x0005) got_rc = Altaircam_PullStillImageV2(0, buf, 16, &got);
}
int main(void)
{
    pretend_absent = 1;
    CHECK(Altaircam_Open("cam") == 0 && pretend_speed == 4 && pretend_size == 0);  /* no camera: nothing set */
    pretend_absent = 0;
    CHECK(Altaircam_Open("cam") == (void *)0x77 && pretend_speed == 0 && pretend_size == 1);
    CHECK(Altaircam_StartPushModeV3(0, data, 0, 0, 0) < 0);          /* no event callback: refused */
    CHECK(Altaircam_StartPushModeV3(0, data, 0, event, (void *)0x1234) == 0);
    CHECK(Altaircam_put_Option(0, 0x0b, 1) == 0 && pretend_trigger == 0);   /* never one picture at a time */
    CHECK(Altaircam_put_Option(0, 0x06, 1) == 0 && pretend_other == 1);     /* other options untouched */
    CHECK(Altaircam_put_ExpoTime(0, 20000) == 0 && pretend_expo == 20000);
    last_event = 0;
    pretend_fire(0x0004, 0);
    CHECK(last_event == 0 && pretend_pulls == 1);                      /* not asked for: taken and dropped */
    CHECK(Altaircam_Trigger(0, 1) == 0 && pretend_trigger == 0);
    pretend_fire(0x0004, 0);
    CHECK(last_event == 0 && pretend_pulls == 2);                      /* begun before it was asked for */
    usleep(12000); Altaircam_Trigger(0, 1); usleep(12000);             /* asked again: the first asking stands */
    pretend_fire(0x0004, 0);                                           /* EVENT_IMAGE */
    CHECK(last_event == 0x0004);
    last_event = 0; pretend_fire(0x0004, 0); CHECK(last_event == 0);   /* one picture for one asking */
    Altaircam_Trigger(0, 1); Altaircam_Trigger(0, 0); usleep(25000);
    pretend_fire(0x0004, 0); CHECK(last_event == 0);                   /* called off */
    Altaircam_Trigger(0, 1); usleep(25000); pretend_fire(0x0004, 0);
    CHECK(got_rc == 0 && got.width == 1280 && got.height == 960);
    CHECK(got.flag == 0 && got.seq == 0 && got.timestamp == 0);        /* nothing invented */
    CHECK(buf[0] == 16);                                               /* bits passed through */
    pretend_fire(0x0005, 1);                                           /* EVENT_STILLIMAGE */
    CHECK(got_rc == 0 && got.width == 1280 && got.flag == 0);
    pretend_disconnect = 1;
    Altaircam_Trigger(0, 1); usleep(25000);
    pretend_fire(0x0004, 0);                                           /* a failed pull keeps its code */
    CHECK(got_rc == (HRESULT)0x8001011f && got.width == 0 && got.height == 0);
    pretend_fire(0x0081, 0);                                           /* EVENT_DISCONNECTED reaches the driver */
    CHECK(last_event == 0x0081);
    pretend_fire(0x0082, 0);                                           /* no-frame timeout too */
    CHECK(last_event == 0x0082);
    pretend_disconnect = 0; pretend_fire(0x0001, 0);                  /* back to live frames */
    CHECK(Altaircam_PullImageV2(0, buf, 8, 0) == 0);                   /* a null info is not touched */
    CHECK(Altaircam_AwbOnce(0, 0, 0) == (HRESULT)0x80004001);
    CHECK(Altaircam_AbbOnce(0, 0, 0) == (HRESULT)0x80004001);
    CHECK(data_calls == 0);
    printf(fails ? "%d failed\n" : "shim: all checks passed\n", fails);
    return fails != 0;
}
