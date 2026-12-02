#include "payload_gate.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>

static unsigned calls;
static uint64_t callback(void *, uint32_t channel, const void *key, const void *packet) {
    if (channel != 17 || key != reinterpret_cast<void *>(18) || packet != reinterpret_cast<void *>(19))
        std::abort();
    ++calls;
    return 0x1200000001ULL;
}
struct TestVec { void *data; uint64_t length; };
static int body_result = 2;
static int body(void *, void *vectors, uint64_t capacity, uint32_t *flags) {
    if (capacity != 3 || *flags != 8) std::abort();
    ++calls;
    auto *iov = static_cast<TestVec *>(vectors);
    iov[0] = {reinterpret_cast<void *>(1), 10};
    iov[1] = {reinterpret_cast<void *>(2), 20};
    return body_result;
}
static uint64_t write_result = 13;
static uint64_t write_data(void *channel, uint64_t stream, const void *data, uint32_t length,
        uint32_t tick, uint32_t flags) {
    if (channel != reinterpret_cast<void *>(21) || stream != 23 || data != reinterpret_cast<void *>(24)
            || length != 40 || tick != 25 || flags != 26) std::abort();
    ++calls;
    return write_result;
}
static uint64_t file_send(void *stream, uint32_t budget) {
    if (stream != reinterpret_cast<void *>(31) || budget != 4096) std::abort();
    ++calls;
    return 77;
}

#if __has_include("expanded_gate.h")
#include "expanded_gate.h"
#else
// Baseline: before these entry points are hooked, the SDK receives every call.
static auto original_h3 = callback;
static auto original_cluster = callback;
static auto original_h3_body = body;
static auto original_cluster_write = write_data;
static auto original_file_send = file_send;
static void (*original_cluster_drain)(void *, uint64_t);
static std::atomic<uint64_t> extra_bytes[3]{};
static auto gate_h3 = callback;
static auto gate_cluster = callback;
static auto gate_h3_body = body;
static auto gate_cluster_write = write_data;
static auto gate_file_send = file_send;
static void gate_cluster_drain(void *wrapper, uint64_t stream) { original_cluster_drain(wrapper, stream); }
#endif

static void drain(void *, uint64_t) {
    gate_cluster_write(reinterpret_cast<void *>(21), 23, reinterpret_cast<void *>(24), 40, 25, 26);
}
static void require(bool result, const char *message) {
    if (!result) { std::fprintf(stderr, "FAIL: %s\n", message); std::exit(1); }
}
int main() {
    original_h3 = callback; original_cluster = callback; original_h3_body = body;
    original_cluster_drain = drain; original_cluster_write = write_data;
    original_file_send = file_send;
    gates_ready = true; block_upload = true;
    auto invoke = [](auto fn) { return fn(nullptr, 17, reinterpret_cast<void *>(18), reinterpret_cast<void *>(19)); };
    require(invoke(gate_h3) == 0 && calls == 0, "HTTP3 blocked before SDK enqueue");
    require(invoke(gate_cluster) == 0 && calls == 0, "cluster blocked before SDK enqueue");
    alignas(8) unsigned char handler[0x260]{};
    TestVec vectors[3]{};
    uint32_t flags = 8;
    require(gate_h3_body(handler, vectors, 3, &flags) == 0 && calls == 0,
            "blocked HTTP3 must finish response rather than suspend a full buffer");
    require(handler[600] == 0 && flags == 9 && vectors[0].length == 0,
            "HTTP3 finishes with EOF, preserves other flags and does not await an enqueue wakeup");
    alignas(8) unsigned char wrapper[0x180]{};
    uint64_t control = 7;
    std::memcpy(wrapper + 0x30, &control, sizeof(control));
    gate_cluster_drain(wrapper, 23);
    require(calls == 0, "buffered cluster media must not reach transport");
    gate_cluster_drain(wrapper, 7);
    require(calls == 1, "cluster control stream remains available");
    require(gate_cluster_write(reinterpret_cast<void *>(21), 23, reinterpret_cast<void *>(24), 40, 25, 26) == 13,
            "QUIC outside media drain remains available");
    require(gate_file_send(reinterpret_cast<void *>(31), 4096) == 0 && calls == 2,
            "File upload stream must stop before content submission");
    block_upload = false;
    flags = 8;
    require(invoke(gate_h3) == 0x1200000001ULL && invoke(gate_cluster) == 0x1200000001ULL,
            "callbacks retain full return bits and parameters");
    require(gate_h3_body(handler, vectors, 3, &flags) == 2 && extra_bytes[0] == 30,
            "HTTP3 counts only returned body vectors");
    body_result = -104;
    require(gate_h3_body(handler, vectors, 3, &flags) == -104 && extra_bytes[0] == 30,
            "HTTP3 no-data result does not add stale vector bytes");
    gate_cluster_drain(wrapper, 23);
    require(extra_bytes[1] == 13, "cluster counts accepted length rather than requested length");
    write_result = 0xfffe40ae00000000ULL;
    require(gate_cluster_write(reinterpret_cast<void *>(21), 23, reinterpret_cast<void *>(24), 40, 25, 26)
            == write_result, "QUIC packed error return is preserved");
    gate_cluster_drain(wrapper, 23);
    require(extra_bytes[1] == 13, "QUIC error adds no accepted bytes");
    require(gate_file_send(reinterpret_cast<void *>(31), 4096) == 77 && extra_bytes[2] == 77,
            "File counts SDK consumption rather than budget");
    gates_ready = false; block_upload = true; body_result = 2;
    require(invoke(gate_h3) == 0x1200000001ULL, "unready HTTP3 transparently calls SDK");
    require(gate_file_send(reinterpret_cast<void *>(31), 4096) == 77, "unready File transparently calls SDK");
    gate_cluster_drain(wrapper, 23);
    require(extra_bytes[0] == 30 && extra_bytes[1] == 13 && extra_bytes[2] == 77,
            "unready hooks do not publish partial metrics");
    std::puts("PASS: HTTP3, cluster media/control, File, ABI, accounting and unready passthrough");
}
