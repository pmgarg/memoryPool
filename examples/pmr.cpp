#include "strata.hpp"
#include <vector>
#include <cstdio>
int main() {
    if (st_init()) return 1;
    strata::resource storage;
    {
        std::pmr::vector<float> samples(&storage);
        samples.reserve(16); // Set capacity before starting work.
        for (int i=0;i<16;i++) samples.push_back(i);
    }
    std::puts("C++ PMR OK");
}
