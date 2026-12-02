#include "payload_gate.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>

static unsigned starts, stops, ticks;
static uint32_t seen_tick, seen_now;
static void start_manager(void *manager) {
    ++starts;
    static_cast<unsigned char *>(manager)[0x128] = 1;
}
static void stop_manager(void *manager) {
    ++stops;
    static_cast<unsigned char *>(manager)[0x128] = 0;
}
static uintptr_t tick_manager(void *, uint32_t tick, uint32_t now) {
    ++ticks; seen_tick = tick; seen_now = now;
    return 0x123456789abcdef0ULL;
}
static bool mps_enabled() { return true; }

#if __has_include("lifecycle_gate.h")
#include "lifecycle_gate.h"
#else
// Baseline: current hooks only gate media writes, not manager lifetime.
static auto original_manager_start = start_manager;
static auto original_manager_tick = tick_manager;
static auto manager_stop = stop_manager;
static auto gate_manager_start = start_manager;
static auto gate_manager_tick = tick_manager;
#endif
#ifndef HUYAPLUS_MPS_LIFECYCLE
static auto original_mps_enabled = mps_enabled;
static auto gate_mps_enabled = mps_enabled;
#endif

static void require(bool ok, const char *message) {
    if (!ok) { std::fprintf(stderr, "FAIL: %s\n", message); std::exit(1); }
}
int main() {
    alignas(8) unsigned char manager[0x130]{};
    original_manager_tick = tick_manager;
    manager_stop = stop_manager;
    original_mps_enabled = mps_enabled;
    gates_ready = true; block_upload = false;
    start_manager(manager);
    require(starts == 1 && manager[0x128] == 1, "allow starts original manager");
    require(gate_manager_tick(manager, 17, 23) == 0x123456789abcdef0ULL
            && ticks == 1 && seen_tick == 17 && seen_now == 23, "allow preserves tick ABI");

    block_upload = true;
    require(!gate_mps_enabled(), "blocked MPS getter must trigger SDK deinit instead of keeping peers alive");
    require(stops == 0, "configuration request does not clean manager on caller thread");
    gate_manager_tick(manager, 18, 24);
    require(stops == 1 && manager[0x128] == 0 && ticks == 1,
            "next SDK tick stops active manager before any receiver maintenance");
    gate_manager_tick(manager, 19, 25);
    require(stops == 1 && ticks == 1, "stopped manager is not repeatedly cleaned or ticked");
    start_manager(manager);
    gate_manager_tick(manager, 19, 25);
    require(stops == 2 && manager[0x128] == 0,
            "SDK may set its active flag again but next tick cleans it without hooking a short start function");

    block_upload = false;
    require(gate_mps_enabled(), "restore exposes original MPS enabled policy for SDK reinit");
    start_manager(manager);
    gate_manager_tick(manager, 20, 26);
    require(starts == 3 && ticks == 2 && manager[0x128] == 1,
            "restore permits SDK start and tick without reusing a saved object pointer");
    gates_ready = false; block_upload = true;
    require(gate_mps_enabled(), "unready MPS getter preserves SDK policy");
    start_manager(manager);
    gate_manager_tick(manager, 21, 27);
    require(starts == 4 && ticks == 3 && stops == 2, "partial hooks remain transparent");
    std::puts("PASS: lifecycle stop on SDK tick, no reconnect, restore, ABI and unready passthrough");
}
