#include "queue_model.h"
#include <assert.h>
#include <stdio.h>
#include <stdint.h>

int main(void) {
    cf_queue queue;
    assert(cf_queue_init(&queue, 5) == 0);
    assert(cf_queue_push(&queue, 3) == 3);
    assert(cf_queue_push(&queue, 4) == 2);
    assert(queue.queued == 5);
    assert(queue.accepted_total == 5);
    assert(queue.rejected_total == 2);
    assert(cf_queue_drain(&queue, 8) == 5);
    assert(queue.queued == 0);
    assert(cf_queue_is_valid(&queue));
    assert(cf_queue_init(&queue, 0) == -1);
    assert(cf_queue_init(&queue, 5) == 0);
    queue.accepted_total = SIZE_MAX;
    assert(cf_queue_push(&queue, 1) == 0);
    assert(queue.queued == 0);
    assert(queue.accepted_total == SIZE_MAX);
    assert(cf_queue_init(&queue, 5) == 0);
    queue.rejected_total = SIZE_MAX;
    assert(cf_queue_push(&queue, 6) == 0);
    assert(queue.queued == 0);
    puts("C queue model: all checks passed");
    return 0;
}
