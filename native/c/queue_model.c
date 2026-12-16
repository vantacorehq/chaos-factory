#include "queue_model.h"
#include <stdint.h>

int cf_queue_init(cf_queue *queue, size_t capacity) {
    if (queue == NULL || capacity == 0) return -1;
    queue->capacity = capacity;
    queue->queued = 0;
    queue->accepted_total = 0;
    queue->rejected_total = 0;
    return 0;
}

size_t cf_queue_push(cf_queue *queue, size_t incoming) {
    size_t available;
    size_t accepted;
    if (!cf_queue_is_valid(queue)) return 0;
    available = queue->capacity - queue->queued;
    accepted = incoming < available ? incoming : available;
    if (accepted > SIZE_MAX - queue->accepted_total ||
        incoming - accepted > SIZE_MAX - queue->rejected_total) {
        return 0;
    }
    queue->queued += accepted;
    queue->accepted_total += accepted;
    queue->rejected_total += incoming - accepted;
    return accepted;
}

size_t cf_queue_drain(cf_queue *queue, size_t amount) {
    size_t drained;
    if (!cf_queue_is_valid(queue)) return 0;
    drained = amount < queue->queued ? amount : queue->queued;
    queue->queued -= drained;
    return drained;
}

int cf_queue_is_valid(const cf_queue *queue) {
    return queue != NULL && queue->capacity > 0 && queue->queued <= queue->capacity;
}
