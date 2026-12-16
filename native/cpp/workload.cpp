#include <cmath>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string>

namespace {
std::uint64_t next_random(std::uint64_t &state) {
    state ^= state >> 12;
    state ^= state << 25;
    state ^= state >> 27;
    return state * 0x2545F4914F6CDD1DULL;
}

struct Result {
    std::uint64_t offered;
    std::uint64_t accepted;
    std::uint64_t dropped;
};

Result simulate(std::uint64_t offered, std::uint64_t capacity, double loss, std::uint64_t seed) {
    if (capacity == 0 || !std::isfinite(loss) || loss < 0.0 || loss > 1.0) {
        throw std::invalid_argument("invalid simulation bounds");
    }
    std::uint64_t state = seed == 0 ? 0x9E3779B97F4A7C15ULL : seed;
    std::uint64_t random_loss = 0;
    for (std::uint64_t i = 0; i < offered; ++i) {
        const double unit = static_cast<double>(next_random(state) >> 11) / 9007199254740992.0;
        if (unit < loss) ++random_loss;
    }
    const std::uint64_t eligible = offered - random_loss;
    const std::uint64_t accepted = eligible < capacity ? eligible : capacity;
    return {offered, accepted, offered - accepted};
}
}

int main(int argc, char **argv) {
    if (argc != 5) {
        std::cerr << "usage: cf-workload OFFERED CAPACITY LOSS_RATE SEED\n";
        return 2;
    }
    try {
        for (int i = 1; i < argc; ++i) {
            if (argv[i][0] == '-') throw std::invalid_argument("negative values are not supported");
        }
        const auto offered = std::stoull(argv[1]);
        const auto capacity = std::stoull(argv[2]);
        const double loss = std::stod(argv[3]);
        const auto seed = std::stoull(argv[4]);
        const auto result = simulate(offered, capacity, loss, seed);
        std::cout << "{\"offered\":" << result.offered
                  << ",\"accepted\":" << result.accepted
                  << ",\"dropped\":" << result.dropped << "}\n";
        return 0;
    } catch (const std::exception &error) {
        std::cerr << "error: " << error.what() << "\n";
        return 2;
    }
}
