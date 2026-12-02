#pragma once
#include "payload_gate.h"

using ManagerStart = void (*)(void *);
using ManagerTick = uintptr_t (*)(void *, uint32_t, uint32_t);
static ManagerStart manager_stop;
static ManagerTick original_manager_tick;
static std::atomic<uint64_t> manager_stops{0}, manager_creates_denied{0};
#define HUYAPLUS_MPS_LIFECYCLE 1
static bool (*original_mps_enabled)();
static std::atomic<uint64_t> mps_disabled_checks{0};
#define HUYAPLUS_PUNCH_LIFECYCLE 1
using PunchCreate = void (*)(void *, uint64_t, uint32_t, const void *, void *, void *, bool);
static PunchCreate original_punch_create;
static void *(*punch_owner)();
static void *(*punch_from_owner)(void *);
static ManagerStart punch_stop;
static std::atomic<uint64_t> punch_stops{0}, punch_creates_denied{0};

static void gate_punch_create(void *manager, uint64_t stream, uint32_t type,
        const void *group, void *link, void *callback, bool quic) {
    if (gates_ready.load(std::memory_order_acquire) && block_upload.load(std::memory_order_relaxed)) {
        punch_creates_denied.fetch_add(1, std::memory_order_relaxed);
        return;
    }
    original_punch_create(manager, stream, type, group, link, callback, quic);
}

static void stop_punch_on_tick() {
    // Both getters only read current SDK-owned pointers; no object is cached.
    void *owner = punch_owner ? punch_owner() : nullptr;
    void *manager = owner && punch_from_owner ? punch_from_owner(owner) : nullptr;
    if (manager && static_cast<unsigned char *>(manager)[0x80]) {
        punch_stop(manager);
        punch_stops.fetch_add(1, std::memory_order_relaxed);
    }
}

static bool gate_mps_enabled() {
    if (gates_ready.load(std::memory_order_acquire) && block_upload.load(std::memory_order_relaxed)) {
        mps_disabled_checks.fetch_add(1, std::memory_order_relaxed);
        return false;
    }
    return original_mps_enabled();
}

#define HUYAPLUS_CREATE_LIFECYCLE 1
using ManagerCreate = void (*)(void *, const void *, uint32_t);
using ManagerSignal = void (*)(void *, const void *, uint32_t, uint32_t, uint32_t);
static ManagerCreate original_manager_create;
static ManagerSignal original_manager_signal;

static void gate_manager_create(void *manager, const void *event, uint32_t kind) {
    if (gates_ready.load(std::memory_order_acquire) && block_upload.load(std::memory_order_relaxed)) {
        manager_creates_denied.fetch_add(1, std::memory_order_relaxed);
        return;
    }
    original_manager_create(manager, event, kind);
}

static void gate_manager_signal(void *manager, const void *event, uint32_t kind, uint32_t flag, uint32_t extra) {
    if (gates_ready.load(std::memory_order_acquire) && block_upload.load(std::memory_order_relaxed)) {
        manager_creates_denied.fetch_add(1, std::memory_order_relaxed);
        return;
    }
    original_manager_signal(manager, event, kind, flag, extra);
}

static uintptr_t gate_manager_tick(void *manager, uint32_t tick, uint32_t now) {
    if (gates_ready.load(std::memory_order_acquire) && block_upload.load(std::memory_order_relaxed)) {
        // The SDK invokes this before taking its receiver locks. Stop on that
        // thread; never retain the object or destroy it from the Java UI thread.
        if (static_cast<unsigned char *>(manager)[0x128]) {
            manager_stop(manager);
            manager_stops.fetch_add(1, std::memory_order_relaxed);
        }
        stop_punch_on_tick();
        // The original inactive branch returns its incoming x0 (this).
        return reinterpret_cast<uintptr_t>(manager);
    }
    return original_manager_tick(manager, tick, now);
}
