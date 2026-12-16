TARGET ?= x86_64
OUT ?= build/$(TARGET)
ifneq ($(filter $(TARGET),aarch64 x86_64),$(TARGET))
$(error TARGET must be x86_64 or aarch64)
endif
ifneq ($(shell uname -m),$(TARGET))
CROSS ?= $(TARGET)-linux-gnu-
endif
CC = $(CROSS)gcc
CXX = $(CROSS)g++
AR = $(CROSS)ar
CFG = include/strata_config.h
FLAGS = -O2 -Wall -Wextra -pthread -Iinclude $(if $(SYSROOT),--sysroot=$(SYSROOT))
CFLAGS += -std=c11 $(FLAGS)
CXXFLAGS += -std=c++17 $(FLAGS)
HAS_PROBE := $(wildcard src/probe.cpp)
PROBE := $(if $(HAS_PROBE),$(OUT)/libstrata_probe.so)
LIB = $(OUT)/libstrata.a

.PHONY: all demo test examples
all: $(LIB) $(PROBE)
.PHONY: toolchain
toolchain:
	@test "$$($(CC) -dumpmachine | cut -d- -f1)" = "$(TARGET)" && \
	 test "$$($(CXX) -dumpmachine | cut -d- -f1)" = "$(TARGET)" || \
	 { echo "Check TARGET=$(TARGET) and CROSS=$(CROSS) for the selected compilers"; exit 1; }
$(OUT): | toolchain
	mkdir -p $@
$(OUT)/pool.o: src/pool.c include/strata.h $(CFG) | $(OUT)
	$(CC) $(CFLAGS) -fPIC -c $< -o $@
$(LIB): $(OUT)/pool.o
	$(AR) rcs $@ $<
$(OUT)/libstrata_probe.so: src/probe.cpp $(wildcard src/hooks.cpp include/strata_heap.h) $(CFG) include/strata.h | $(OUT)
	$(CXX) $(CXXFLAGS) -shared -fPIC -ftls-model=initial-exec -Wl,-z,defs,-z,nodelete $(filter %.cpp,$^) -o $@
$(OUT)/example-c: examples/basic.c $(LIB)
	$(CC) $(CFLAGS) -Wl,-E $^ -o $@
$(OUT)/example-cpp: examples/pmr.cpp $(LIB) include/strata.hpp
	$(CXX) $(CXXFLAGS) -Wl,-E $(filter-out %.hpp,$^) -o $@
examples: $(OUT)/example-c $(OUT)/example-cpp
demo: all $(OUT)/workload
$(OUT)/workload: examples/workload.cpp $(LIB) include/strata.hpp
	$(CXX) $(CXXFLAGS) -Wl,-E -fno-builtin-malloc -fno-builtin-free $< $(LIB) -o $@
$(OUT)/test: tests/core.cpp $(LIB) include/strata.hpp
	$(CXX) $(CXXFLAGS) $< $(LIB) -o $@
test: all examples $(OUT)/test
	$(RUN) $(OUT)/test
	$(RUN) $(OUT)/example-c
	$(RUN) $(OUT)/example-cpp
	! nm -u $(LIB) | grep -E ' (malloc|calloc|realloc|free|mmap|aligned_alloc)$$'

$(OUT)/noheap: tests/noheap.cpp $(LIB) $(PROBE)
	$(CXX) $(CXXFLAGS) -fno-builtin-malloc -fno-builtin-free $< $(LIB) -L$(OUT) -lstrata_probe -Wl,-rpath,'$$ORIGIN' -o $@
.PHONY: audit
audit: $(OUT)/noheap
	$(RUN) $(OUT)/noheap

$(OUT)/ownership: tests/ownership.cpp $(LIB) include/strata.hpp
	$(CXX) $(CXXFLAGS) -Wl,--wrap=pthread_mutex_trylock $< $(LIB) -o $@
$(OUT)/noexceptions: examples/pmr.cpp $(LIB) include/strata.hpp
	$(CXX) $(CXXFLAGS) -fno-exceptions -fno-rtti $< $(LIB) -o $@
.PHONY: extended
extended: $(OUT)/ownership $(OUT)/noexceptions
	$(RUN) $(OUT)/ownership
	$(RUN) $(OUT)/noexceptions

.PHONY: benchmark
benchmark: $(OUT)/benchmark
	$(RUN) $(OUT)/benchmark
$(OUT)/benchmark: tests/benchmark.cpp $(LIB)
	$(CXX) $(CXXFLAGS) $^ -o $@
