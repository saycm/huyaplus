#include "expanded_gate.h"
#include "lifecycle_gate.h"
#include <android/log.h>
#include <jni.h>
#include <dlfcn.h>
#include <link.h>
#include <cstring>

using HookFunction = int (*)(void *, void *, void **);
using UnhookFunction = int (*)(void *);
using NativeOnModuleLoaded = void (*)(const char *, void *);
struct NativeAPIEntries {
    uint32_t version;
    HookFunction hook_func;
    UnhookFunction unhook_func;
};
static HookFunction hook_function;
static UnhookFunction unhook_function;
#ifdef HUYAPLUS_NET_DIAG
#include "traffic_diagnostic.h"
#endif
static std::atomic<int> install_state{0};
static std::atomic<uint64_t> mini_denied{0};
static uint64_t (*original_mini)();
static const char *target_name = "libhymediatrans.so";
static constexpr unsigned char expected_id[] = {
    0x18,0xe2,0xa6,0x66,0x2a,0xb8,0x6d,0x47,0xd4,0x07,
    0x59,0xcc,0xbb,0x51,0x7d,0x1e,0x69,0x21,0x01,0x1b
};

static uint64_t gate_mini() {
    if (gates_ready.load(std::memory_order_acquire) && block_upload.load(std::memory_order_relaxed)) {
        mini_denied.fetch_add(1, std::memory_order_relaxed);
        return 0;
    }
    return original_mini();
}

static bool matches_build(uintptr_t base) {
    const auto *header = reinterpret_cast<const Elf64_Ehdr *>(base);
    if (std::memcmp(header->e_ident, ELFMAG, SELFMAG) != 0 || header->e_machine != EM_AARCH64)
        return false;
    const auto *phdr = reinterpret_cast<const Elf64_Phdr *>(base + header->e_phoff);
    for (unsigned i = 0; i < header->e_phnum; i++) {
        if (phdr[i].p_type != PT_NOTE) continue;
        uintptr_t at = base + phdr[i].p_vaddr;
        uintptr_t end = at + phdr[i].p_memsz;
        while (at + sizeof(Elf64_Nhdr) <= end) {
            const auto *note = reinterpret_cast<const Elf64_Nhdr *>(at);
            uintptr_t name = at + sizeof(Elf64_Nhdr);
            uintptr_t value = name + ((note->n_namesz + 3U) & ~3U);
            uintptr_t next = value + ((note->n_descsz + 3U) & ~3U);
            if (next > end || next <= at) return false;
            if (note->n_type == NT_GNU_BUILD_ID && note->n_namesz == 4 &&
                    std::memcmp(reinterpret_cast<void *>(name), "GNU\0", 4) == 0)
                return note->n_descsz == sizeof(expected_id) &&
                        std::memcmp(reinterpret_cast<void *>(value), expected_id, sizeof(expected_id)) == 0;
            at = next;
        }
    }
    return false;
}

static void install(uintptr_t base) {
    if (!hook_function) return;
    int waiting = 0;
    if (!install_state.compare_exchange_strong(waiting, 1)) return;
    if (!matches_build(base)) {
        install_state = -1;
        __android_log_print(ANDROID_LOG_WARN, "HuyaP2PUpload", "native library build mismatch; no hooks installed");
        return;
    }
    // These are ELF RVAs, not Ghidra's image-base-adjusted virtual addresses.
    manager_stop = reinterpret_cast<ManagerStart>(base + 0x49b79c);
    punch_owner = reinterpret_cast<void *(*)()>(base + 0x3258cc);
    punch_from_owner = reinterpret_cast<void *(*)(void *)>(base + 0x325a38);
    punch_stop = reinterpret_cast<ManagerStart>(base + 0x519b94);
    struct Hook { uintptr_t rva; void *replacement; void **original; };
    Hook hooks[] = {
#ifdef HUYAPLUS_NET_DIAG
        {0x4670e0, reinterpret_cast<void *>(observe_udp), reinterpret_cast<void **>(&original_udp)},
        {0x470640, reinterpret_cast<void *>(observe_webrtc), reinterpret_cast<void **>(&original_webrtc)},
#else
        {0x4670e0, reinterpret_cast<void *>(gate_udp), reinterpret_cast<void **>(&original_udp)},
        {0x470640, reinterpret_cast<void *>(gate_webrtc), reinterpret_cast<void **>(&original_webrtc)},
#endif
        {0x3abc3c, reinterpret_cast<void *>(gate_mini), reinterpret_cast<void **>(&original_mini)},
        {0x4b976c, reinterpret_cast<void *>(record_bytes), reinterpret_cast<void **>(&original_record_bytes)},
        {0x4de6c4, reinterpret_cast<void *>(gate_mps_write), reinterpret_cast<void **>(&original_mps_write)},
        {0x67b1f8, reinterpret_cast<void *>(gate_mps), reinterpret_cast<void **>(&original_mps)},
        {0x5e5fd0, reinterpret_cast<void *>(gate_h3), reinterpret_cast<void **>(&original_h3)},
        {0x5e5d50, reinterpret_cast<void *>(gate_h3_body), reinterpret_cast<void **>(&original_h3_body)},
        {0x682230, reinterpret_cast<void *>(gate_cluster), reinterpret_cast<void **>(&original_cluster)},
        {0x6829d0, reinterpret_cast<void *>(gate_cluster_drain), reinterpret_cast<void **>(&original_cluster_drain)},
        {0x5e71c0, reinterpret_cast<void *>(gate_cluster_write), reinterpret_cast<void **>(&original_cluster_write)},
        {0x54311c, reinterpret_cast<void *>(gate_file_send), reinterpret_cast<void **>(&original_file_send)},
        {0x49bbf8, reinterpret_cast<void *>(gate_manager_create), reinterpret_cast<void **>(&original_manager_create)},
        {0x49bdd8, reinterpret_cast<void *>(gate_manager_signal), reinterpret_cast<void **>(&original_manager_signal)},
        {0x49e618, reinterpret_cast<void *>(gate_manager_tick), reinterpret_cast<void **>(&original_manager_tick)},
        {0x50c87c, reinterpret_cast<void *>(gate_mps_enabled), reinterpret_cast<void **>(&original_mps_enabled)},
        {0x519e38, reinterpret_cast<void *>(gate_punch_create), reinterpret_cast<void **>(&original_punch_create)},
#ifdef HUYAPLUS_NET_DIAG
        {0x6ceae4, reinterpret_cast<void *>(observe_encode_frame), reinterpret_cast<void **>(&original_encode_frame)},
        {0x681e5c, reinterpret_cast<void *>(observe_mps_control), reinterpret_cast<void **>(&original_mps_control)},
#endif
    };
    const unsigned count = sizeof(hooks) / sizeof(hooks[0]);
    unsigned installed = 0;
    for (; installed < count; ++installed) {
        Hook &hook = hooks[installed];
        if (hook_function(reinterpret_cast<void *>(base + hook.rva), hook.replacement, hook.original) != 0)
            break;
    }
    if (installed != count) {
        gates_ready = false;
        __android_log_print(ANDROID_LOG_WARN, "HuyaP2PUpload", "hook failed at %x; blocking disabled",
                static_cast<unsigned>(hooks[installed].rva));
        while (installed) {
            uintptr_t rva = hooks[--installed].rva;
            int result = unhook_function(reinterpret_cast<void *>(base + rva));
            if (result != 0) __android_log_print(ANDROID_LOG_WARN, "HuyaP2PUpload", "rollback %x=%d", static_cast<unsigned>(rva), result);
        }
        install_state = -3;
    } else {
        gates_ready.store(true, std::memory_order_release);
        install_state = 2;
    }
    __android_log_print(ANDROID_LOG_INFO, "HuyaP2PUpload", "native gates status=%d enabled=%d build=18e2a666",
            install_state.load(), gates_ready.load() && block_upload.load());
}

static void on_loaded(const char *name, void *handle) {
#ifdef HUYAPLUS_NET_DIAG
    if (name && std::strstr(name, "libhyssl.so") && hook_function) install_ssl_observer(handle);
#endif
    if (!name || !std::strstr(name, target_name)) return;
    void *symbol = dlsym(handle, "_ZN10HYTransMod17onUpdateP2PConfigEPN7hytrans11IMediaEventE");
    Dl_info info{};
    if (symbol && dladdr(symbol, &info) && info.dli_fbase)
        install(reinterpret_cast<uintptr_t>(info.dli_fbase));
}

extern "C" __attribute__((visibility("default"), used))
NativeOnModuleLoaded native_init(const NativeAPIEntries *entries) {
    if (entries && entries->version == 2 && entries->hook_func && entries->unhook_func) {
        hook_function = entries->hook_func;
        unhook_function = entries->unhook_func;
    }
    return on_loaded;
}

extern "C" JNIEXPORT void JNICALL
Java_io_github_saycm_huyaplus_NativeP2pGuard_configure(JNIEnv *, jclass, jboolean enabled) {
    block_upload.store(enabled, std::memory_order_relaxed);
#ifdef HUYAPLUS_NET_DIAG
    if (enabled) diag_start();
#endif
    if (!hook_function || !unhook_function) {
        install_state = -2;
        return;
    }
    // Run only after System.loadLibrary returns; never dlopen recursively from native_init.
    dl_iterate_phdr([](dl_phdr_info *info, size_t, void *) {
#ifdef HUYAPLUS_NET_DIAG
        if (info->dlpi_name && std::strstr(info->dlpi_name, "libhyssl.so")) {
            void *handle = dlopen(info->dlpi_name, RTLD_NOW | RTLD_NOLOAD);
            if (handle) { install_ssl_observer(handle); dlclose(handle); }
        }
#endif
        if (info->dlpi_name && std::strstr(info->dlpi_name, target_name)) {
            install(info->dlpi_addr);
        }
        return 0;
    }, nullptr);
}

extern "C" JNIEXPORT jlongArray JNICALL
Java_io_github_saycm_huyaplus_NativeP2pGuard_snapshot(JNIEnv *env, jclass) {
#ifdef HUYAPLUS_NET_DIAG
    diag_flush();
#endif
    jlong values[] = {install_state.load(), block_upload.load(), gates_ready.load() && block_upload.load(),
        static_cast<jlong>(allowed[0].load()), static_cast<jlong>(blocked[0].load()),
        static_cast<jlong>(allowed[1].load()), static_cast<jlong>(blocked[1].load()),
        static_cast<jlong>(mini_denied.load()), static_cast<jlong>(sdk_sent_bytes.load()),
        static_cast<jlong>(mps_allowed.load()), static_cast<jlong>(mps_blocked.load()),
        static_cast<jlong>(mps_sent_bytes.load()),
        static_cast<jlong>(extra_allowed[0].load()), static_cast<jlong>(extra_blocked[0].load()), static_cast<jlong>(extra_bytes[0].load()),
        static_cast<jlong>(extra_allowed[1].load()), static_cast<jlong>(extra_blocked[1].load()), static_cast<jlong>(extra_bytes[1].load()),
        static_cast<jlong>(extra_allowed[2].load()), static_cast<jlong>(extra_blocked[2].load()), static_cast<jlong>(extra_bytes[2].load()),
        static_cast<jlong>(manager_stops.load()), static_cast<jlong>(manager_creates_denied.load()),
        static_cast<jlong>(mps_disabled_checks.load()),
        static_cast<jlong>(punch_stops.load()), static_cast<jlong>(punch_creates_denied.load())};
    const unsigned count = sizeof(values) / sizeof(values[0]);
    jlongArray result = env->NewLongArray(count);
    if (result) env->SetLongArrayRegion(result, 0, count, values);
    return result;
}
