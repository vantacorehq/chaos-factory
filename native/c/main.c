#include "queue_model.h"
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>

static int parse_size(const char *text, size_t *value) {
    char *end = NULL;
    unsigned long long parsed;
    if (text == NULL || text[0] == '-' || text[0] == '\0') return -1;
    errno = 0;
    parsed = strtoull(text, &end, 10);
    if (errno != 0 || end == text || *end != '\0' || parsed > (size_t)-1) return -1;
    *value = (size_t)parsed;
    return 0;
}

int main(int argc, char **argv) {
    cf_queue queue;
    size_t capacity, incoming, drain, accepted, drained;
    if (argc != 4) {
        fprintf(stderr, "usage: cf-queue CAPACITY INCOMING DRAIN\n");
        return 2;
    }
    if (parse_size(argv[1], &capacity) || parse_size(argv[2], &incoming) ||
        parse_size(argv[3], &drain) || cf_queue_init(&queue, capacity) != 0) {
        fprintf(stderr, "error: invalid numeric input or zero capacity\n");
        return 2;
    }
    accepted = cf_queue_push(&queue, incoming);
    drained = cf_queue_drain(&queue, drain);
    printf("{\"accepted\":%zu,\"rejected\":%zu,\"drained\":%zu,\"remaining\":%zu}\n",
           accepted, incoming - accepted, drained, queue.queued);
    return cf_queue_is_valid(&queue) ? 0 : 1;
}
