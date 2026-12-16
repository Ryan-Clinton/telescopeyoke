/*
 * The five calls INDI 1.9.9's indi_altair_ccd needs that the legacy Altair
 * library (libaltaircamlegacy 24.11330, the only one that opens the GPCAM
 * MT9M034M, USB 16d0:0b2a) does not have. Preloaded into that driver only;
 * everything else it calls comes from the legacy library itself.
 *
 * Why push mode is turned into pull mode: the driver already has a complete
 * pull path (ToupBase::eventPullCallBack: EVENT_IMAGE -> PullImageV2), and
 * itself switches to StartPullModeWithCallback after a change of mode. So
 * StartPushModeV3 starts the legacy pull mode with the driver's own event
 * callback: every event (exposure, image, error, disconnected, timeout)
 * reaches the driver unchanged, and frames come through its own pull code.
 * The data callback is never called. This needs no change to INDI and is the
 * capture path guidecam.py has used on this camera.
 *
 * Nothing is invented: frame info carries the width and height the legacy
 * call returns; flag is 0, so seq and timestamp are marked as not given.
 */
#include <string.h>

typedef int HRESULT;     /* as both SDK headers define it on Linux */
typedef void *HAltaircam;
#define E_NOTIMPL ((HRESULT)0x80004001)
#define E_POINTER ((HRESULT)0x80004003)

typedef struct {
    unsigned width, height;
    unsigned flag;              /* ALTAIRCAM_FRAMEINFO_FLAG_*: none set */
    unsigned seq;
    unsigned long long timestamp;
} AltaircamFrameInfoV2;        /* as in INDI 1.9.9's altaircam.h */

typedef void (*EVENT_CB)(unsigned event, void *ctx);
typedef void (*DATA_CB_V3)(const void *data, const AltaircamFrameInfoV2 *info, int snap, void *ctx);

/* From the legacy library (resolved at load time from libaltaircam.so). */
HRESULT Altaircam_StartPullModeWithCallback(HAltaircam h, EVENT_CB cb, void *ctx);
HRESULT Altaircam_PullImage(HAltaircam h, void *data, int bits, unsigned *w, unsigned *hh);
HRESULT Altaircam_PullStillImage(HAltaircam h, void *data, int bits, unsigned *w, unsigned *hh);

HRESULT Altaircam_StartPushModeV3(HAltaircam h, DATA_CB_V3 data_cb, void *data_ctx,
                                  EVENT_CB event_cb, void *event_ctx)
{
    (void)data_cb; (void)data_ctx;
    if (!event_cb)
        return E_POINTER;   /* without the event callback no frame would ever be fetched */
    return Altaircam_StartPullModeWithCallback(h, event_cb, event_ctx);
}

static HRESULT fill(HRESULT rc, unsigned w, unsigned hh, AltaircamFrameInfoV2 *info)
{
    if (info) {
        memset(info, 0, sizeof *info);
        if (rc >= 0) { info->width = w; info->height = hh; }
    }
    return rc;
}

HRESULT Altaircam_PullImageV2(HAltaircam h, void *data, int bits, AltaircamFrameInfoV2 *info)
{
    unsigned w = 0, hh = 0;
    HRESULT rc = Altaircam_PullImage(h, data, bits, &w, &hh);
    return fill(rc, w, hh, info);
}

HRESULT Altaircam_PullStillImageV2(HAltaircam h, void *data, int bits, AltaircamFrameInfoV2 *info)
{
    unsigned w = 0, hh = 0;
    HRESULT rc = Altaircam_PullStillImage(h, data, bits, &w, &hh);
    return fill(rc, w, hh, info);
}

/* White and black balance: colour cameras only; the GPCAM is mono. */
HRESULT Altaircam_AwbOnce(HAltaircam h, void *cb, void *ctx) { (void)h; (void)cb; (void)ctx; return E_NOTIMPL; }
HRESULT Altaircam_AbbOnce(HAltaircam h, void *cb, void *ctx) { (void)h; (void)cb; (void)ctx; return E_NOTIMPL; }
