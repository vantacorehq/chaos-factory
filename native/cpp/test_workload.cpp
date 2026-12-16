#define main workload_cli_main
#include "workload.cpp"
#undef main
#include <cassert>

int main() {
    const auto first = simulate(100, 80, 0.1, 42);
    const auto second = simulate(100, 80, 0.1, 42);
    assert(first.accepted == second.accepted);
    assert(first.dropped == second.dropped);
    assert(first.accepted + first.dropped == first.offered);
    bool rejected = false;
    try { (void)simulate(10, 0, 0.0, 1); } catch (const std::invalid_argument &) { rejected = true; }
    assert(rejected);
    rejected = false;
    try { (void)simulate(10000001, 100, 0.0, 1); } catch (const std::invalid_argument &) { rejected = true; }
    assert(rejected);
}
