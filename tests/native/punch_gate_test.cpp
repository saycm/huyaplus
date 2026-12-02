#include "lifecycle_gate.h"
#include <cstdio>
#include <cstdlib>
static unsigned creates, cleanups;
static unsigned char owner[32], punch[0x90];
static void *get_owner() { return owner; }
static void *get_manager(void *value) { if (value != owner) std::abort(); return punch; }
static void stop_punch(void *value) { if (value != punch) std::abort(); ++cleanups; punch[0x80] = 0; }
static void create_punch(void *manager, uint64_t id, uint32_t type, const void *group, void *link, void *callback, bool quic) {
    if (manager != punch || id != 0x123456789abcdef0ULL || type != 9
            || group != reinterpret_cast<void *>(1) || link != reinterpret_cast<void *>(2)
            || callback != reinterpret_cast<void *>(3) || !quic) std::abort();
    ++creates;
}
#ifndef HUYAPLUS_PUNCH_LIFECYCLE
static auto punch_owner = get_owner;
static auto punch_from_owner = get_manager;
static auto punch_stop = stop_punch;
static auto original_punch_create = create_punch;
static auto gate_punch_create = create_punch;
static void stop_punch_on_tick() { }
#endif
static void require(bool ok, const char *message) {
    if (!ok) { std::fprintf(stderr, "FAIL: %s\n", message); std::exit(1); }
}
int main() {
    punch_owner = get_owner; punch_from_owner = get_manager; punch_stop = stop_punch;
    original_punch_create = create_punch;
    auto create = [] { gate_punch_create(punch, 0x123456789abcdef0ULL, 9,
            reinterpret_cast<void *>(1), reinterpret_cast<void *>(2), reinterpret_cast<void *>(3), true); };
    gates_ready = true; block_upload = true;
    punch[0x80] = 1;
    stop_punch_on_tick();
    require(cleanups == 1 && punch[0x80] == 0, "independent QUIC manager must clean its existing wrappers");
    stop_punch_on_tick();
    require(cleanups == 1, "inactive punch manager is not repeatedly stopped");
    create();
    require(creates == 0, "late FileP2P requests cannot create another QUIC wrapper");
    block_upload = false; create();
    require(creates == 1, "restore preserves all seven parameters including 64-bit stream ID");
    gates_ready = false; block_upload = true; create();
    require(creates == 2, "unready punch hook is transparent");
    std::puts("PASS: independent QUIC cleanup, no wrapper recreation, full ABI and restore");
}
