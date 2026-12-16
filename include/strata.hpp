#pragma once
#include "strata.h"
#include <memory_resource>
#include <exception>
namespace strata {
class resource final : public std::pmr::memory_resource {
public:
    resource() noexcept = default;
    explicit resource(uint32_t tag) noexcept : tag_(tag) {}
private:
    uint32_t tag_ = 0;
    void *do_allocate(std::size_t bytes, std::size_t alignment) override {
#if ST_TRACE
        if (auto *p = st_acquire(bytes, alignment, tag_, nullptr)) return p;
#else
        if (auto *p = st_alloc(bytes, alignment)) return p;
#endif
#if defined(__cpp_exceptions)
        throw std::bad_alloc{};
#else
        std::terminate();
#endif
    }
    void do_deallocate(void *p, std::size_t, std::size_t) override {
        if (st_free(p)) std::terminate();
    }
    bool do_is_equal(const std::pmr::memory_resource& other) const noexcept override {
        return this == &other;
    }
};
}
