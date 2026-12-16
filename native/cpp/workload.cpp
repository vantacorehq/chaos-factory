#include <charconv>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <system_error>

namespace {
constexpr std::uint64_t kMaxOffered = 10'000'000;

std::uint64_t parse_u64(std::string_view text, const char *name) {
    std::uint64_t value = 0;
    const auto result = std::from_chars(text.data(), text.data() + text.size(), value);
    if (text.empty() || result.ec != std::errc{} || result.ptr != text.data() + text.size()) {
        throw std::invalid_argument(std::string(name) + " must be an unsigned integer");
    }
    return value;
}

double parse_rate(std::string_view text) {
    double value = 0.0;
    const auto result = std::from_chars(
        text.data(), text.data() + text.size(), value, std::chars_format::general
    );
    if (text.empty() || result.ec != std::errc{} || result.ptr != text.data() + text.size() ||
        !std::isfinite(value) || value < 0.0 || value > 1.0) {
        throw std::invalid_argument("LOSS_RATE must be finite and between 0 and 1");
    }
    return value;
}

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
    if (offered > kMaxOffered || capacity == 0 || !std::isfinite(loss) ||
        loss < 0.0 || loss > 1.0) {
        throw std::invalid_argument("simulation bounds are outside supported limits");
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
        const auto offered = parse_u64(argv[1], "OFFERED");
        const auto capacity = parse_u64(argv[2], "CAPACITY");
        const auto loss = parse_rate(argv[3]);
        const auto seed = parse_u64(argv[4], "SEED");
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
