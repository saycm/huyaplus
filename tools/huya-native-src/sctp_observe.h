#pragma once
#include <cstddef>
#include <cstdint>

struct SctpObservation {
    bool valid = false;
    unsigned chunks[256]{};
    unsigned data_bytes = 0;
    uint32_t data_prefix = 0;
};

static unsigned be16(const unsigned char *p) { return (unsigned(p[0]) << 8) | p[1]; }
static uint32_t be32(const unsigned char *p) {
    return (uint32_t(p[0]) << 24) | (uint32_t(p[1]) << 16) | (uint32_t(p[2]) << 8) | p[3];
}

static SctpObservation inspect_sctp(const void *buffer, size_t size) {
    SctpObservation result;
    const auto *data = static_cast<const unsigned char *>(buffer);
    if (!buffer || size < 16 || !be16(data) || !be16(data + 2)) return result;
    size_t at = 12;
    while (at + 4 <= size) {
        unsigned type = data[at], length = be16(data + at + 2);
        if (length < 4 || length > size - at) return SctpObservation{};
        result.chunks[type]++;
        if (type == 0) {
            if (length < 16) return SctpObservation{};
            result.data_bytes += length - 16;
            if (length >= 20) result.data_prefix = be32(data + at + 16);
        }
        at += (length + 3u) & ~3u;
    }
    result.valid = at == size;
    return result;
}
