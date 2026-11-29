/* SPDX-License-Identifier: MIT
 * Run the installed PipeWire SPA graph in-process, without a daemon or sound
 * device. stdin: interleaved stereo float32; stdout: interleaved float32.
 */
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <pipewire/pipewire.h>
#include <spa/filter-graph/filter-graph.h>
#include <spa/support/plugin-loader.h>

struct host {
    struct spa_support support[32];
    uint32_t n_support, inputs, outputs;
};

static struct spa_handle *load(void *data, const char *factory, const struct spa_dict *info)
{
    struct host *h = data;
    const char *library = spa_dict_lookup(info, SPA_KEY_LIBRARY_NAME);
    return pw_load_spa_handle(library, factory, info, h->n_support, h->support);
}

static int unload(void *data, struct spa_handle *handle)
{
    (void)data;
    return pw_unload_spa_handle(handle);
}

static const struct spa_plugin_loader_methods loader_methods = {
    SPA_VERSION_PLUGIN_LOADER_METHODS, .load = load, .unload = unload
};

static void info(void *data, const struct spa_filter_graph_info *i)
{
    struct host *h = data;
    h->inputs = i->n_inputs;
    h->outputs = i->n_outputs;
}

static const struct spa_filter_graph_events events = {
    SPA_VERSION_FILTER_GRAPH_EVENTS, .info = info
};

int main(int argc, char **argv)
{
    if (argc != 5) {
        fprintf(stderr, "usage: graph-host GRAPH_JSON RATE BLOCK OUTPUT_CHANNELS\n");
        return 2;
    }
    unsigned block = (unsigned)strtoul(argv[3], NULL, 10);
    unsigned channels = (unsigned)strtoul(argv[4], NULL, 10);
    if (!block || block > 8192 || (channels != 2 && channels != 4)) return 2;
    FILE *f = fopen(argv[1], "rb");
    if (!f) { perror("graph file"); return 2; }
    if (fseek(f, 0, SEEK_END) < 0) return 2;
    long size = ftell(f);
    if (size < 0 || size > 1000000 || fseek(f, 0, SEEK_SET) < 0) return 2;
    char *text = calloc((size_t)size + 1, 1);
    if (!text || fread(text, 1, (size_t)size, f) != (size_t)size) return 2;
    fclose(f);

    pw_init(NULL, NULL);
    struct host h = {0};
    h.n_support = pw_get_support(h.support, 30);
    struct spa_plugin_loader loader = {
        SPA_INTERFACE_INIT(SPA_TYPE_INTERFACE_PluginLoader, SPA_VERSION_PLUGIN_LOADER,
                           &loader_methods, &h)
    };
    h.support[h.n_support++] = SPA_SUPPORT_INIT(SPA_TYPE_INTERFACE_PluginLoader, &loader);
    struct spa_dict_item items[] = {
        SPA_DICT_ITEM("filter.graph", text),
        SPA_DICT_ITEM("clock.quantum-limit", argv[3]),
        SPA_DICT_ITEM("filter-graph.n_inputs", "2"),
        SPA_DICT_ITEM("filter-graph.n_outputs", argv[4])
    };
    struct spa_dict props = SPA_DICT_INIT_ARRAY(items);
    struct spa_handle *handle = pw_load_spa_handle("filter-graph/libspa-filter-graph",
        "filter.graph", &props, h.n_support, h.support);
    if (!handle) { perror("load PipeWire filter graph"); return 1; }
    struct spa_filter_graph *graph;
    int result = spa_handle_get_interface(handle, SPA_TYPE_INTERFACE_FilterGraph, (void **)&graph);
    if (result < 0) { fprintf(stderr, "graph interface: %s\n", strerror(-result)); return 1; }
    struct spa_hook listener;
    spa_filter_graph_add_listener(graph, &listener, &events, &h);
    struct spa_dict_item activation[] = {
        SPA_DICT_ITEM("audio.rate", argv[2]),
        SPA_DICT_ITEM("filter-graph.n_inputs", "2"),
        SPA_DICT_ITEM("filter-graph.n_outputs", argv[4])
    };
    struct spa_dict activate = SPA_DICT_INIT_ARRAY(activation);
    result = spa_filter_graph_activate(graph, &activate);
    if (result < 0) { fprintf(stderr, "activate: %s\n", strerror(-result)); return 1; }
    if (h.inputs != 2 || h.outputs != channels) {
        fprintf(stderr, "unexpected graph channels: %u -> %u\n", h.inputs, h.outputs);
        return 1;
    }
    float *interleaved = calloc(block * channels, sizeof(float));
    float *input[2], *output[4];
    for (unsigned c = 0; c < 2; c++) input[c] = calloc(block, sizeof(float));
    for (unsigned c = 0; c < channels; c++) output[c] = calloc(block, sizeof(float));
    if (!interleaved || !input[0] || !input[1]) return 2;
    for (unsigned c = 0; c < channels; c++) if (!output[c]) return 2;
    size_t frames;
    while ((frames = fread(interleaved, 2 * sizeof(float), block, stdin)) > 0) {
        for (unsigned i = 0; i < frames; i++)
            for (unsigned c = 0; c < 2; c++) input[c][i] = interleaved[2 * i + c];
        result = spa_filter_graph_process(graph, (const void **)input, (void **)output, (uint32_t)frames);
        if (result < 0) { fprintf(stderr, "process: %s\n", strerror(-result)); return 1; }
        for (unsigned i = 0; i < frames; i++)
            for (unsigned c = 0; c < channels; c++) interleaved[channels * i + c] = output[c][i];
        if (fwrite(interleaved, channels * sizeof(float), frames, stdout) != frames) return 2;
    }
    if (ferror(stdin)) return 2;
    spa_filter_graph_deactivate(graph);
    spa_hook_remove(&listener);
    pw_unload_spa_handle(handle);
    pw_deinit();
    for (unsigned c = 0; c < 2; c++) free(input[c]);
    for (unsigned c = 0; c < channels; c++) free(output[c]);
    free(interleaved);
    free(text);
    return 0;
}
