#ifndef CHAOS_FACTORY_QUEUE_MODEL_H
#define CHAOS_FACTORY_QUEUE_MODEL_H

#include <stddef.h>

typedef struct {
    size_t capacity;
    size_t queued;
    size_t accepted_total;
    size_t rejected_total;
} cf_queue;

int cf_queue_init(cf_queue *queue, size_t capacity);
size_t cf_queue_push(cf_queue *queue, size_t incoming);
size_t cf_queue_drain(cf_queue *queue, size_t amount);
int cf_queue_is_valid(const cf_queue *queue);

#endif
