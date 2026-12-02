#include "p2p_guard.cpp"
#include <cstdio>
#include <cstdlib>
#include <vector>

static uintptr_t image_base;
static unsigned attempt, fail_at;
static std::vector<uintptr_t> attached, detached;
static void require(bool ok, const char *message) {
    if (!ok) { std::fprintf(stderr, "FAIL: %s\n", message); std::exit(1); }
}
static int attach(void *address, void *, void **original) {
    require(!gates_ready, "no partial hook set may publish ready");
    if (attempt++ == fail_at) return -1;
    attached.push_back(reinterpret_cast<uintptr_t>(address));
    *original = reinterpret_cast<void *>(1);
    return 0;
}
static int detach(void *address) {
    detached.push_back(reinterpret_cast<uintptr_t>(address));
    return 0;
}
int main() {
    alignas(16) unsigned char image[512]{};
    auto *header = reinterpret_cast<Elf64_Ehdr *>(image);
    std::memcpy(header->e_ident, ELFMAG, SELFMAG);
    header->e_machine = EM_AARCH64;
    header->e_phoff = sizeof(Elf64_Ehdr);
    header->e_phnum = 1;
    auto *program = reinterpret_cast<Elf64_Phdr *>(image + header->e_phoff);
    program->p_type = PT_NOTE;
    program->p_vaddr = 256;
    program->p_memsz = 36;
    auto *note = reinterpret_cast<Elf64_Nhdr *>(image + 256);
    note->n_type = NT_GNU_BUILD_ID; note->n_namesz = 4; note->n_descsz = sizeof(expected_id);
    std::memcpy(image + 268, "GNU\0", 4);
    std::memcpy(image + 272, expected_id, sizeof(expected_id));
    image_base = reinterpret_cast<uintptr_t>(image);
    hook_function = attach; unhook_function = detach; block_upload = true;
    for (fail_at = 0; fail_at < 17; ++fail_at) {
        install_state = 0; gates_ready = false; attempt = 0; attached.clear(); detached.clear();
        install(image_base);
        require(install_state == -3 && !gates_ready, "failure disables blocking");
        require(attached.size() == fail_at && detached.size() == fail_at, "rollback covers every successful hook");
        for (unsigned i = 0; i < fail_at; ++i)
            require(detached[i] == attached[fail_at - 1 - i], "rollback is reverse order");
    }
    install_state = 0; attempt = 0; attached.clear(); detached.clear();
    install(image_base);
    require(install_state == 2 && gates_ready && attached.size() == 17, "all seventeen hooks enable together");
    gates_ready = false; install_state = 0; attached.clear();
    image[272] ^= 1;
    install(image_base);
    require(install_state == -1 && !gates_ready && attached.empty(), "other BuildID remains untouched");
    std::puts("PASS: 17 failure positions, reverse rollback, complete readiness and BuildID rejection");
}
