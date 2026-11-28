/* SPDX-License-Identifier: MIT */

#include <stdio.h>
#include <stdlib.h>
#include <pipewire/pipewire.h>
#include <spa/filter-graph/filter-graph.h>

enum { MAX_CHANNELS = 64, MAX_BLOCK = 512, MAX_GRAPH = 262144 };

int main(int argc, char **argv)
{
    if (argc != 6)
        return 2;
    unsigned inputs = strtoul(argv[3], NULL, 10);
    unsigned outputs = strtoul(argv[4], NULL, 10);
    unsigned block = strtoul(argv[5], NULL, 10);
    if (!inputs || inputs > MAX_CHANNELS || !outputs || outputs > MAX_CHANNELS || !block || block > MAX_BLOCK)
        return 2;

    FILE *file = fopen(argv[1], "r");
    if (!file)
        return 3;
    char specification[MAX_GRAPH];
    size_t bytes = fread(specification, 1, sizeof(specification) - 1, file);
    int truncated = ferror(file) || fgetc(file) != EOF;
    fclose(file);
    if (truncated)
        return 3;
    specification[bytes] = 0;

    pw_init(&argc, &argv);
    struct pw_main_loop *loop = pw_main_loop_new(NULL);
    if (!loop)
        return 4;
    struct pw_context *context = pw_context_new(
        pw_main_loop_get_loop(loop), pw_properties_new("config.name", "client.conf", NULL), 0
    );
    if (!context)
        return 4;

    pw_context_add_spa_lib(context, "^filter.graph$", "filter-graph/libspa-filter-graph");
    pw_context_add_spa_lib(context, "^filter.graph.plugin.builtin$", "filter-graph/libspa-filter-graph-plugin-builtin");
    pw_context_add_spa_lib(context, "^filter.graph.plugin.ladspa$", "filter-graph/libspa-filter-graph-plugin-ladspa");
    struct spa_dict_item settings[] = {
        {"filter.graph", specification}, {"clock.quantum-limit", argv[5]},
        {"filter-graph.n_inputs", argv[3]}, {"filter-graph.n_outputs", argv[4]},
    };
    struct spa_handle *handle = pw_context_load_spa_handle(context, "filter.graph", &SPA_DICT_INIT_ARRAY(settings));
    struct spa_filter_graph *graph;
    if (!handle || spa_handle_get_interface(handle, SPA_TYPE_INTERFACE_FilterGraph, (void **)&graph) < 0)
        return 5;
    struct spa_dict_item activation[] = {{"audio.rate", argv[2]}};
    if (spa_filter_graph_activate(graph, &SPA_DICT_INIT_ARRAY(activation)) < 0)
        return 6;

    float input[MAX_CHANNELS][MAX_BLOCK], output[MAX_CHANNELS][MAX_BLOCK];
    const void *in_channels[MAX_CHANNELS];
    void *out_channels[MAX_CHANNELS];
    float packed[MAX_CHANNELS * MAX_BLOCK];
    for (unsigned c = 0; c < inputs; c++)
        in_channels[c] = input[c];
    for (unsigned c = 0; c < outputs; c++)
        out_channels[c] = output[c];

    size_t frames;
    while ((frames = fread(packed, inputs * sizeof(float), block, stdin)) > 0) {
        for (size_t i = 0; i < frames; i++)
            for (unsigned c = 0; c < inputs; c++)
                input[c][i] = packed[i * inputs + c];
        if (spa_filter_graph_process(graph, in_channels, out_channels, frames) < 0)
            return 7;
        for (size_t i = 0; i < frames; i++)
            for (unsigned c = 0; c < outputs; c++)
                packed[i * outputs + c] = output[c][i];
        if (fwrite(packed, outputs * sizeof(float), frames, stdout) != frames)
            return 8;
    }
    if (ferror(stdin) || fflush(stdout) != 0)
        return 8;

    spa_filter_graph_deactivate(graph);
    pw_unload_spa_handle(handle);
    pw_context_destroy(context);
    pw_main_loop_destroy(loop);
    pw_deinit();
    return 0;
}
