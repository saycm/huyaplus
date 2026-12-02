#include "payload_gate.h"
#include <cstdio>
#include <cstdlib>
#include <initializer_list>

static unsigned calls;
static uint64_t recorded;
static void fake_record(void *stream, uint32_t length) {
    if (stream != reinterpret_cast<void *>(0x2345)) std::abort();
    recorded += length;
}
static uint64_t fake_send(void *manager, uintptr_t peer, uint32_t command, void *packet) {
    if (manager != reinterpret_cast<void *>(0x1234) || peer != 0x5678 ||
            packet != reinterpret_cast<void *>(0x9010)) std::abort();
    calls++;
    return 0x1234567800000000ULL | command;
}

static void require(bool condition, const char *message) {
    if (!condition) {
        std::fprintf(stderr, "FAIL: %s\n", message);
        std::exit(1);
    }
}

int main() {
    original_record_bytes = fake_record;
    record_bytes(reinterpret_cast<void *>(0x2345), 100);
    record_bytes(reinterpret_cast<void *>(0x2345), 16384);
    require(sdk_sent_bytes.load() == 16484 && recorded == 16484,
            "SDK bytes must sum actual lengths and preserve original accounting");
    original_udp = fake_send;
    original_webrtc = fake_send;
    block_upload = true;
    require(gate_udp(reinterpret_cast<void *>(0x1234), 0x5678, 0xca23,
                    reinterpret_cast<void *>(0x9010)) == (0x1234567800000000ULL | 0xca23),
            "incomplete hook installation must not block traffic");
    gates_ready = true;
    for (SendPacket gate : {gate_udp, gate_webrtc}) {
        block_upload = false;
        for (uint32_t command : {0x28a8U, 0x29a8U, 0xca23U, 0x7cf23U, 0x28cd24U, 0x2ee902U}) {
            unsigned before = calls;
            require(gate(reinterpret_cast<void *>(0x1234), 0x5678, command,
                         reinterpret_cast<void *>(0x9010)) == (0x1234567800000000ULL | command),
                    "disabled gate changed original return value");
            require(calls == before + 1, "disabled gate swallowed packet");
        }
        block_upload = true;
        for (uint32_t command : {0x28a8U, 0x29a8U, 0xca23U, 0x7cf23U}) {
            unsigned before = calls;
            require(gate(reinterpret_cast<void *>(0x1234), 0x5678, command,
                         reinterpret_cast<void *>(0x9010)) == 0,
                    "media payload was forwarded while upload blocking enabled");
            require(calls == before, "blocked payload reached original network sender");
        }
        for (uint32_t command = 0; command < 0x1000000; ++command) {
            if (command == 0x28a8 || command == 0x29a8 || command == 0xca23 || command == 0x7cf23) continue;
            unsigned before = calls;
            require(gate(reinterpret_cast<void *>(0x1234), 0x5678, command,
                         reinterpret_cast<void *>(0x9010)) == (0x1234567800000000ULL | command),
                    "signaling or unknown command return value changed");
            require(calls == before + 1, "non-media command blocked");
        }
    }
    std::puts("PASS: exact SDK byte lengths preserved; both gates block media; all other 24-bit commands preserved");
}
