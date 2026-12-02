#pragma once
#include "sctp_observe.h"
#include <time.h>
#include <mutex>
#include <map>
#include <cstdio>
#include <sys/socket.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <string>

static std::atomic<uint64_t> diag_until_ms{0};
static std::atomic<uint64_t> diag_last_flush{0};
static std::mutex diag_mutex;
struct DiagCounter { uint64_t count = 0, bytes = 0; };
static std::map<uint64_t, DiagCounter> diag_counts;
using SslWrite = int (*)(void *, const void *, int);
using SslVersion = const char *(*)(const void *);
using SslFd = int (*)(const void *);
static SslWrite original_ssl_write;
static SslVersion ssl_version;
static SslFd ssl_fd;
using SslServerName = const char *(*)(const void *, int);
static SslServerName ssl_server_name;
static std::map<std::string, DiagCounter> diag_tls;
static std::atomic<bool> ssl_installed{false};
using EncodeQuicFrame = int64_t (*)(void *, uint64_t, void *);
using MpsControl = void (*)(void *, uint32_t, void *);
static EncodeQuicFrame original_encode_frame;
static MpsControl original_mps_control;

static uint64_t monotonic_ms() {
    timespec now{};
    clock_gettime(CLOCK_MONOTONIC, &now);
    return uint64_t(now.tv_sec) * 1000 + now.tv_nsec / 1000000;
}
static bool diag_active() { return monotonic_ms() < diag_until_ms.load(); }
static uint32_t little32(const unsigned char *data) {
    return uint32_t(data[0]) | (uint32_t(data[1]) << 8) | (uint32_t(data[2]) << 16) | (uint32_t(data[3]) << 24);
}
static void diag_count(unsigned category, uint32_t code, uint64_t bytes) {
    if (!diag_active()) return;
    std::lock_guard<std::mutex> lock(diag_mutex);
    uint64_t key = (uint64_t(category) << 32) | code;
    if (diag_counts.size() >= 256 && !diag_counts.count(key)) return;
    auto &counter = diag_counts[key];
    counter.count++;
    counter.bytes += bytes;
}
static void diag_flush() {
    uint64_t now = monotonic_ms(), last = diag_last_flush.load();
    if (!last || now - last < 5000 || !diag_last_flush.compare_exchange_strong(last, now)) return;
    std::lock_guard<std::mutex> lock(diag_mutex);
    for (const auto &entry : diag_counts) {
        __android_log_print(ANDROID_LOG_INFO, "HuyaNetDiag",
            "category=%u code=%x calls=%llu bytes=%llu",
            unsigned(entry.first >> 32), unsigned(entry.first),
            (unsigned long long)entry.second.count, (unsigned long long)entry.second.bytes);
    }
    for (const auto &entry : diag_tls) {
        __android_log_print(ANDROID_LOG_INFO, "HuyaNetDiag", "tls %s calls=%llu bytes=%llu",
            entry.first.c_str(), (unsigned long long)entry.second.count,
            (unsigned long long)entry.second.bytes);
    }
}
static void diag_start() {
    uint64_t now = monotonic_ms();
    std::lock_guard<std::mutex> lock(diag_mutex);
    diag_counts.clear();
    diag_tls.clear();
    diag_last_flush = now;
    diag_until_ms = now + 45000;
    __android_log_print(ANDROID_LOG_INFO, "HuyaNetDiag", "observing 45s; no network payload bodies or keys logged");
}

static std::string socket_endpoint(int fd, bool peer) {
    sockaddr_storage address{};
    socklen_t size = sizeof(address);
    int status = peer ? getpeername(fd, reinterpret_cast<sockaddr *>(&address), &size)
                      : getsockname(fd, reinterpret_cast<sockaddr *>(&address), &size);
    if (status != 0) return "unknown";
    char ip[INET6_ADDRSTRLEN]{};
    unsigned port = 0;
    if (address.ss_family == AF_INET) {
        auto *value = reinterpret_cast<sockaddr_in *>(&address);
        inet_ntop(AF_INET, &value->sin_addr, ip, sizeof(ip));
        port = ntohs(value->sin_port);
    } else if (address.ss_family == AF_INET6) {
        auto *value = reinterpret_cast<sockaddr_in6 *>(&address);
        inet_ntop(AF_INET6, &value->sin6_addr, ip, sizeof(ip));
        port = ntohs(value->sin6_port);
    }
    return std::string(ip) + ":" + std::to_string(port);
}

static std::string safe_hostname(const char *value) {
    if (!value) return "unknown";
    size_t length = strnlen(value, 254);
    if (!length || length > 253) return "unknown";
    for (size_t i = 0; i < length; ++i) {
        char c = value[i];
        if (!((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
              (c >= '0' && c <= '9') || c == '.' || c == '-')) return "unknown";
    }
    return std::string(value, length);
}

static void observe_tls_metadata(void *ssl, const void *data, int length, void *caller) {
    int fd = ssl_fd ? ssl_fd(ssl) : -1;
    Dl_info location{};
    std::string source = "unknown";
    if (dladdr(caller, &location) && location.dli_fname && location.dli_fbase) {
        const char *name = strrchr(location.dli_fname, '/');
        char offset[32];
        snprintf(offset, sizeof(offset), "+%zx", uintptr_t(caller) - uintptr_t(location.dli_fbase));
        source = std::string(name ? name + 1 : location.dli_fname) + offset;
    }
    const auto *raw = static_cast<const unsigned char *>(data);
    const char *protocol = length > 0 && (raw[0] & 0x0f) == 2 && (raw[0] & 0x80)
        ? ((raw[0] & 0x40) ? "ws-binary-compressed" : "ws-binary") : "other";
    if (length >= 4 && (!memcmp(raw, "GET ", 4) || !memcmp(raw, "POST", 4) ||
                       !memcmp(raw, "PUT ", 4) || !memcmp(raw, "HEAD", 4))) protocol = "http";
    std::string key = "local=" + socket_endpoint(fd, false) + " peer=" + socket_endpoint(fd, true)
        + " host=" + safe_hostname(ssl_server_name ? ssl_server_name(ssl, 0) : nullptr)
        + " source=" + source + " protocol=" + protocol;
    std::lock_guard<std::mutex> lock(diag_mutex);
    if (diag_tls.size() >= 128 && !diag_tls.count(key)) return;
    auto &counter = diag_tls[key];
    counter.count++;
    counter.bytes += length;
}

static int observe_ssl_write(void *ssl, const void *data, int length) {
    int result = original_ssl_write(ssl, data, length);
    if (!diag_active() || result <= 0 || result > length) return result;
    observe_tls_metadata(ssl, data, result, __builtin_return_address(0));
    const char *version = ssl_version ? ssl_version(ssl) : nullptr;
    if (version && std::strncmp(version, "DTLS", 4) == 0) {
        SctpObservation packet = inspect_sctp(data, size_t(result));
        diag_count(3, packet.valid ? 1 : 0, result);
        if (packet.valid) {
            for (unsigned type = 0; type < 256; ++type)
                for (unsigned i = 0; i < packet.chunks[type]; ++i) diag_count(4, type, 0);
            if (packet.data_bytes) diag_count(5, packet.data_prefix, packet.data_bytes);
        }
    } else {
        diag_count(6, 0, result);
        const auto *raw = static_cast<const unsigned char *>(data);
        if (result >= 6 && (raw[0] & 0x7f) == 2 && (raw[1] & 0x80)) {
            size_t at = 2;
            uint64_t payload = raw[1] & 0x7f;
            if (payload == 126 && result >= 8) { payload = be16(raw + at); at += 2; }
            else if (payload == 127 && result >= 14) { payload = 0; for (unsigned i=0;i<8;++i) payload=(payload<<8)|raw[at+i]; at += 8; }
            if (payload >= 10 && at + 14 <= size_t(result)) {
                unsigned char header[10];
                for (unsigned i=0;i<10;++i) header[i] = raw[at+4+i] ^ raw[at+(i&3)];
                diag_count(20, little32(header), payload);
                diag_count(21, little32(header + 4), payload);
            }
        }
    }
    return result;
}

static void install_ssl_observer(void *handle) {
    if (ssl_installed.exchange(true)) return;
    void *entry = dlsym(handle, "SSL_write");
    ssl_version = reinterpret_cast<SslVersion>(dlsym(handle, "SSL_get_version"));
    ssl_fd = reinterpret_cast<SslFd>(dlsym(handle, "SSL_get_fd"));
    ssl_server_name = reinterpret_cast<SslServerName>(dlsym(handle, "SSL_get_servername"));
    int status = entry && ssl_version
        ? hook_function(entry, reinterpret_cast<void *>(observe_ssl_write), reinterpret_cast<void **>(&original_ssl_write)) : -99;
    __android_log_print(ANDROID_LOG_INFO, "HuyaNetDiag", "SSL_write observer installed=%d", status);
}

static uint64_t observe_udp(void *manager, uintptr_t peer, uint32_t command, void *packet) {
    diag_count(1, command, 0);
    return gate_udp(manager, peer, command, packet);
}
static uint64_t observe_webrtc(void *manager, uintptr_t peer, uint32_t command, void *packet) {
    diag_count(2, command, 0);
    return gate_webrtc(manager, peer, command, packet);
}

static int64_t observe_encode_frame(void *output, uint64_t capacity, void *frame) {
    int64_t result = original_encode_frame(output, capacity, frame);
    if (result < 0 || !diag_active()) return result;
    const auto *raw = static_cast<const unsigned char *>(frame);
    unsigned type = raw[0];
    diag_count(7, type, uint64_t(result));
    if (type == 8) {
        uint64_t stream, count, bytes = 0;
        std::memcpy(&stream, raw + 8, 8);
        std::memcpy(&count, raw + 0x18, 8);
        if (count <= 256) {
            for (uint64_t i = 0; i < count; ++i) {
                uint64_t length;
                std::memcpy(&length, raw + 0x28 + i * 16, 8);
                bytes += length;
            }
            diag_count(8, uint32_t(stream), bytes);
            if (count && bytes >= 10) {
                const unsigned char *data;
                uint64_t length;
                std::memcpy(&data, raw + 0x20, sizeof(data));
                std::memcpy(&length, raw + 0x28, sizeof(length));
                if (data && length >= 10) {
                    diag_count(22, little32(data), bytes);
                    diag_count(23, little32(data + 4), bytes);
                }
            }
        }
    }
    return result;
}

static void observe_mps_control(void *wrapper, uint32_t command, void *object) {
    diag_count(9, command, 0);
    original_mps_control(wrapper, command, object);
}
