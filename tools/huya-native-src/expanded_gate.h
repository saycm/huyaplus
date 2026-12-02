#pragma once
#include "payload_gate.h"
#include <cstring>

// Exact BuildID only. Counters are SDK body/transport consumption, not wire TX.
static MpsStreamData original_h3, original_cluster;
using H3Body = int (*)(void *, void *, uint64_t, uint32_t *);
using ClusterDrain = void (*)(void *, uint64_t);
using ClusterWrite = uint64_t (*)(void *, uint64_t, const void *, uint32_t, uint32_t, uint32_t);
using FileSend = uint64_t (*)(void *, uint32_t);
static H3Body original_h3_body;
static ClusterDrain original_cluster_drain;
static ClusterWrite original_cluster_write;
static FileSend original_file_send;
static std::atomic<uint64_t> extra_allowed[3]{}, extra_blocked[3]{}, extra_bytes[3]{};
static thread_local bool cluster_media_drain;

static uint64_t extra_callback(unsigned route, MpsStreamData original, void *session,
        uint32_t channel, const void *key, const void *packet) {
    if (gates_ready.load(std::memory_order_acquire) && block_upload.load(std::memory_order_relaxed)) {
        extra_blocked[route].fetch_add(1, std::memory_order_relaxed);
        return 0;
    }
    return original(session, channel, key, packet);
}

static uint64_t gate_h3(void *session, uint32_t channel, const void *key, const void *packet) {
    return extra_callback(0, original_h3, session, channel, key, packet);
}

static uint64_t gate_cluster(void *session, uint32_t channel, const void *key, const void *packet) {
    return extra_callback(1, original_cluster, session, channel, key, packet);
}

static int gate_h3_body(void *handler, void *vectors, uint64_t capacity, uint32_t *flags) {
    if (gates_ready.load(std::memory_order_acquire) && block_upload.load(std::memory_order_relaxed)) {
        extra_blocked[0].fetch_add(1, std::memory_order_relaxed);
        // Native completed-response branch. Suspending a full queue with -104
        // would wait for an enqueue that cannot succeed. Restore permits NEW
        // peer responses; this response finishes instead of needing a wakeup.
        *flags |= 1;
        return 0;
    }
    int result = original_h3_body(handler, vectors, capacity, flags);
    if (gates_ready.load(std::memory_order_acquire) && result > 0 && static_cast<uint64_t>(result) <= capacity) {
        struct Vec { const void *data; uint64_t length; };
        const auto *iov = static_cast<const Vec *>(vectors);
        uint64_t length = 0;
        for (int i = 0; i < result; ++i) length += iov[i].length;
        extra_allowed[0].fetch_add(1, std::memory_order_relaxed);
        extra_bytes[0].fetch_add(length, std::memory_order_relaxed);
    }
    return result;
}

static void gate_cluster_drain(void *wrapper, uint64_t stream) {
    uint64_t control;
    std::memcpy(&control, static_cast<unsigned char *>(wrapper) + 0x30, sizeof(control));
    const bool media = stream != control;
    if (media && gates_ready.load(std::memory_order_acquire) && block_upload.load(std::memory_order_relaxed)) {
        extra_blocked[1].fetch_add(1, std::memory_order_relaxed);
        return;
    }
    struct Scope {
        bool previous;
        explicit Scope(bool media) : previous(cluster_media_drain) { cluster_media_drain = media; }
        ~Scope() { cluster_media_drain = previous; }
    } scope(media);
    original_cluster_drain(wrapper, stream);
}

static uint64_t gate_cluster_write(void *channel, uint64_t stream, const void *data,
        uint32_t length, uint32_t tick, uint32_t flags) {
    bool counted = cluster_media_drain && gates_ready.load(std::memory_order_acquire);
    if (counted && block_upload.load(std::memory_order_relaxed)) {
        extra_blocked[1].fetch_add(1, std::memory_order_relaxed);
        return 0;
    }
    uint64_t result = original_cluster_write(channel, stream, data, length, tick, flags);
    uint32_t consumed = static_cast<uint32_t>(result);
    if (counted && (result >> 32) == 0 && consumed > 0 && consumed <= length) {
        extra_allowed[1].fetch_add(1, std::memory_order_relaxed);
        extra_bytes[1].fetch_add(consumed, std::memory_order_relaxed);
    }
    return result;
}

static uint64_t gate_file_send(void *stream, uint32_t budget) {
    if (gates_ready.load(std::memory_order_acquire) && block_upload.load(std::memory_order_relaxed)) {
        extra_blocked[2].fetch_add(1, std::memory_order_relaxed);
        return 0;
    }
    uint64_t result = original_file_send(stream, budget);
    if (gates_ready.load(std::memory_order_acquire) && result > 0 && result <= budget) {
        extra_allowed[2].fetch_add(1, std::memory_order_relaxed);
        extra_bytes[2].fetch_add(result, std::memory_order_relaxed);
    }
    return result;
}
