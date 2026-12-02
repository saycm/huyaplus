#pragma once
#include <atomic>
#include <cstdint>

using SendPacket = uint64_t (*)(void *, uintptr_t, uint32_t, void *);
static std::atomic<bool> block_upload{false};
static std::atomic<bool> gates_ready{false};
static SendPacket original_udp = nullptr;
static SendPacket original_webrtc = nullptr;
static std::atomic<uint64_t> allowed[2]{};
static std::atomic<uint64_t> blocked[2]{};
using RecordBytes = void (*)(void *, uint32_t);
static RecordBytes original_record_bytes;
static std::atomic<uint64_t> sdk_sent_bytes{0};
using MpsStreamData = uint64_t (*)(void *, uint32_t, const void *, const void *);
using MpsWrite = int (*)(void *, const void *, uint32_t);
static MpsStreamData original_mps;
static MpsWrite original_mps_write;
static std::atomic<uint64_t> mps_allowed{0}, mps_blocked{0}, mps_sent_bytes{0};
static thread_local unsigned mps_depth = 0;

static int gate_mps_write(void *connection, const void *data, uint32_t length) {
    // The same wrapper serves ordinary WebRTC, already counted by record_bytes.
    if (mps_depth && gates_ready.load(std::memory_order_acquire)) {
        if (block_upload.load(std::memory_order_relaxed)) {
            mps_blocked.fetch_add(1, std::memory_order_relaxed);
            return 0;
        }
        mps_allowed.fetch_add(1, std::memory_order_relaxed);
        // SDK submission/attempt lengths: the wrapper can still reject the connection.
        mps_sent_bytes.fetch_add(length, std::memory_order_relaxed);
    }
    return original_mps_write(connection, data, length);
}

static uint64_t gate_mps(void *session, uint32_t channel, const void *key, const void *packet) {
    if (gates_ready.load(std::memory_order_acquire) && block_upload.load(std::memory_order_relaxed)) {
        mps_blocked.fetch_add(1, std::memory_order_relaxed);
        return 0;
    }
    struct Scope {
        Scope() { ++mps_depth; }
        ~Scope() { --mps_depth; }
    } scope;
    return original_mps(session, channel, key, packet);
}

static void record_bytes(void *stream, uint32_t length) {
    sdk_sent_bytes.fetch_add(length, std::memory_order_relaxed);
    original_record_bytes(stream, length);
}

static bool is_media(uint32_t command) {
    return command == 0x28a8 || command == 0x29a8 || command == 0xca23 || command == 0x7cf23;
}

static uint64_t gate_send(unsigned route, SendPacket original, void *manager,
        uintptr_t peer, uint32_t command, void *packet) {
    if (is_media(command)) {
        if (gates_ready.load(std::memory_order_acquire) && block_upload.load(std::memory_order_relaxed)) {
            blocked[route].fetch_add(1, std::memory_order_relaxed);
            return 0;
        }
        allowed[route].fetch_add(1, std::memory_order_relaxed);
    }
    return original(manager, peer, command, packet);
}

static uint64_t gate_udp(void *manager, uintptr_t peer, uint32_t command, void *packet) {
    return gate_send(0, original_udp, manager, peer, command, packet);
}

static uint64_t gate_webrtc(void *manager, uintptr_t peer, uint32_t command, void *packet) {
    return gate_send(1, original_webrtc, manager, peer, command, packet);
}
