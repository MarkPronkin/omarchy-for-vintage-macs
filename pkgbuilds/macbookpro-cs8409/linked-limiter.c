/* SPDX-License-Identifier: MIT */

#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

/* Minimal LADSPA 1.1 declarations for the shared library boundary. */
typedef struct {
    int descriptor;
    float minimum, maximum;
} PortHint;

typedef struct Descriptor {
    unsigned long id;
    const char *label;
    int properties;
    const char *name, *maker, *copyright;
    unsigned long port_count;
    const int *port_types;
    const char *const *port_names;
    const PortHint *port_hints;
    void *implementation;
    void *(*instantiate)(const struct Descriptor *, unsigned long);
    void (*connect_port)(void *, unsigned long, float *);
    void (*activate)(void *);
    void (*run)(void *, unsigned long);
    void (*run_adding)(void *, unsigned long);
    void (*set_run_adding_gain)(void *, float);
    void (*deactivate)(void *);
    void (*cleanup)(void *);
} Descriptor;

enum { CHANNELS = 4, CEILING = 2 * CHANNELS, LATENCY, PORTS };
enum { INPUT = 1, OUTPUT = 2, CONTROL = 4, AUDIO = 8 };

struct peak {
    uint64_t frame;
    float magnitude;
};

struct limiter {
    float *ports[PORTS];
    float (*delay)[CHANNELS];
    struct peak *peaks;
    unsigned long frames, position, capacity;
    uint64_t frame, head, tail;
    float gain, release;
};

static void cleanup(void *handle)
{
    struct limiter *limiter = handle;
    free(limiter->delay);
    free(limiter->peaks);
    free(limiter);
}

static void *instantiate(const Descriptor *descriptor, unsigned long rate)
{
    (void)descriptor;
    if (rate < 8000 || rate > 384000)
        return NULL;
    struct limiter *limiter = calloc(1, sizeof(*limiter));
    if (!limiter)
        return NULL;
    limiter->frames = (rate + 199) / 200;
    limiter->capacity = limiter->frames + 2;
    limiter->delay = calloc(limiter->frames, sizeof(*limiter->delay));
    limiter->peaks = calloc(limiter->capacity, sizeof(*limiter->peaks));
    limiter->release = expf(-1.0f / (0.080f * rate));
    limiter->gain = 1.0f;
    if (!limiter->delay || !limiter->peaks) {
        cleanup(limiter);
        return NULL;
    }
    return limiter;
}

static void connect_port(void *handle, unsigned long port, float *data)
{
    struct limiter *limiter = handle;
    if (port < PORTS)
        limiter->ports[port] = data;
}

static void activate(void *handle)
{
    struct limiter *limiter = handle;
    limiter->frame = limiter->head = limiter->tail = limiter->position = 0;
    limiter->gain = 1;
    memset(limiter->delay, 0, limiter->frames * sizeof(*limiter->delay));
    if (limiter->ports[LATENCY])
        *limiter->ports[LATENCY] = limiter->frames;
}

static void run(void *handle, unsigned long frames)
{
    struct limiter *limiter = handle;
    float limit = limiter->ports[CEILING] ? *limiter->ports[CEILING] : 0.50118723f;
    limit = isfinite(limit) ? fmaxf(.01f, fminf(limit, 1)) : 0.50118723f;
    if (limiter->ports[LATENCY])
        *limiter->ports[LATENCY] = limiter->frames;

    for (unsigned long i = 0; i < frames; i++, limiter->frame++) {
        float input[CHANNELS], peak = 0;
        for (int channel = 0; channel < CHANNELS; channel++) {
            float sample = limiter->ports[channel][i];
            input[channel] = isfinite(sample) ? sample : 0;
            peak = fmaxf(peak, fabsf(input[channel]));
        }

        uint64_t oldest = limiter->frame > limiter->frames ? limiter->frame - limiter->frames : 0;
        /* The deque holds the descending peaks between the delayed sample and the input. */
        while (limiter->head < limiter->tail
               && limiter->peaks[limiter->head % limiter->capacity].frame < oldest)
            limiter->head++;
        while (limiter->head < limiter->tail
               && limiter->peaks[(limiter->tail - 1) % limiter->capacity].magnitude <= peak)
            limiter->tail--;
        limiter->peaks[limiter->tail % limiter->capacity] = (struct peak){limiter->frame, peak};
        limiter->tail++;

        float maximum = limiter->peaks[limiter->head % limiter->capacity].magnitude;
        float allowed = maximum > limit ? limit / maximum : 1;
        limiter->gain = allowed < limiter->gain ? allowed
            : allowed + limiter->release * (limiter->gain - allowed);
        float *delayed = limiter->delay[limiter->position];
        for (int channel = 0; channel < CHANNELS; channel++) {
            float output = delayed[channel] * limiter->gain;
            limiter->ports[CHANNELS + channel][i] = fminf(limit, fmaxf(-limit, output));
            delayed[channel] = input[channel];
        }
        limiter->position = (limiter->position + 1) % limiter->frames;
    }
}

const Descriptor *ladspa_descriptor(unsigned long index)
{
    static const int types[] = {
        INPUT | AUDIO, INPUT | AUDIO, INPUT | AUDIO, INPUT | AUDIO,
        OUTPUT | AUDIO, OUTPUT | AUDIO, OUTPUT | AUDIO, OUTPUT | AUDIO,
        INPUT | CONTROL, OUTPUT | CONTROL,
    };
    static const char *const names[] = {
        "In FL", "In FR", "In RL", "In RR", "Out FL", "Out FR", "Out RL", "Out RR",
        "Ceiling", "latency",
    };
    static const PortHint hints[PORTS] = {[CEILING] = {1 | 2, .01f, 1}};
    static const Descriptor descriptor = {
        .id = 0x4d5714,
        .label = "mbp143_linked_limiter",
        .name = "MacBookPro14,3 four-channel lookahead limiter",
        .maker = "MacBookPro14,3 audio project",
        .copyright = "MIT",
        .port_count = PORTS,
        .port_types = types,
        .port_names = names,
        .port_hints = hints,
        .instantiate = instantiate,
        .connect_port = connect_port,
        .activate = activate,
        .run = run,
        .cleanup = cleanup,
    };
    return index == 0 ? &descriptor : NULL;
}
