#include "payload_gate.h"
#include <cstdio>
#include <cstdlib>

static unsigned callbacks;
static unsigned writes;
static int fake_write(void *connection, const void *data, uint32_t length) {
    if (connection != reinterpret_cast<void *>(0x1111) ||
            data != reinterpret_cast<void *>(0x2222) || length != 100) std::abort();
    ++writes;
    return 7;
}
static uint64_t fake_mps(void *session, uint32_t channel, const void *key, const void *packet) {
    if (session != reinterpret_cast<void *>(0x3333) || channel != 0x4444 ||
            key != reinterpret_cast<void *>(0x5555) || packet != reinterpret_cast<void *>(0x6666))
        std::abort();
    ++callbacks;
    if (gate_mps_write(reinterpret_cast<void *>(0x1111), reinterpret_cast<void *>(0x2222), 100) != 7)
        std::abort();
    return 0x1234567800000001ULL;
}
static void require(bool condition, const char *message) {
    if (!condition) {
        std::fprintf(stderr, "FAIL: %s\n", message);
        std::exit(1);
    }
}
static uint64_t call_mps() {
    return gate_mps(reinterpret_cast<void *>(0x3333), 0x4444,
                    reinterpret_cast<void *>(0x5555), reinterpret_cast<void *>(0x6666));
}
int main() {
    original_mps = fake_mps;
    original_mps_write = fake_write;
    block_upload = true;
    require(call_mps() == 0x1234567800000001ULL && writes == 1,
            "incomplete installation must forward the callback and original return");
    require(mps_sent_bytes.load() == 0, "incomplete installation must not publish partial counts");
    gates_ready = true;
    unsigned before = callbacks;
    require(call_mps() == 0 && callbacks == before && writes == 1,
            "blocking an existing mini session must not enter its sender");
    require(mps_blocked.load() == 1 && mps_sent_bytes.load() == 0,
            "blocked callback must not add sent bytes");
    block_upload = false;
    require(call_mps() == 0x1234567800000001ULL && writes == 2,
            "resuming upload must preserve all callback parameters and return bits");
    require(mps_allowed.load() == 1 && mps_sent_bytes.load() == 100,
            "allowed MPS wrapper length must be counted once");
    require(gate_mps_write(reinterpret_cast<void *>(0x1111), reinterpret_cast<void *>(0x2222), 100) == 7,
            "ordinary WebRTC wrapper return must be preserved");
    require(mps_sent_bytes.load() == 100, "ordinary WebRTC must not be double counted as MPS");
    block_upload = true;
    gate_mps_write(reinterpret_cast<void *>(0x1111), reinterpret_cast<void *>(0x2222), 100);
    require(writes == 4, "unscoped wrapper traffic must remain untouched");
    require(mps_sent_bytes.load() == 100 && mps_blocked.load() == 1,
            "non-MPS writes must not affect mini counters");
    std::puts("PASS: existing mini callbacks blocked; restore and ABI preserved; scoped byte count avoids double counting");
}
