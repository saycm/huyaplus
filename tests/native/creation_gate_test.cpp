#include "lifecycle_gate.h"
#include <cstdio>
#include <cstdlib>
static unsigned creates;
static void create(void *manager, const void *event, uint32_t kind) {
    if (manager != reinterpret_cast<void *>(1) || event != reinterpret_cast<void *>(2) || kind != 3) std::abort();
    ++creates;
}
static void fake_signal(void *manager, const void *event, uint32_t kind, uint32_t flag, uint32_t extra) {
    if (manager != reinterpret_cast<void *>(1) || event != reinterpret_cast<void *>(2)
            || kind != 3 || flag != 0x12345678 || extra != 0x98765432) std::abort();
    ++creates;
}
#ifndef HUYAPLUS_CREATE_LIFECYCLE
static auto original_manager_create = create;
static auto original_manager_signal = fake_signal;
static auto gate_manager_create = create;
static auto gate_manager_signal = fake_signal;
#endif
static void require(bool ok, const char *message) {
    if (!ok) { std::fprintf(stderr, "FAIL: %s\n", message); std::exit(1); }
}
int main() {
    original_manager_create = create; original_manager_signal = fake_signal;
    auto both = [] {
        gate_manager_create(reinterpret_cast<void *>(1), reinterpret_cast<void *>(2), 3);
        gate_manager_signal(reinterpret_cast<void *>(1), reinterpret_cast<void *>(2), 3, 0x12345678, 0x98765432);
    };
    gates_ready = true; block_upload = true;
    both();
    require(creates == 0, "in-flight P2P requests cannot create receivers after manager stop");
    block_upload = false; both();
    require(creates == 2, "restore forwards both create ABIs without truncating arguments");
    gates_ready = false; block_upload = true; both();
    require(creates == 4, "unready creation hooks are transparent");
    std::puts("PASS: no late P2P construction, restored ABI and unready passthrough");
}
