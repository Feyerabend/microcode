# Chapter 13's machine on a Pico 2 W: make firmware (in the chapter folder)
# builds build/pico-<platform>/micro_pico.uf2, after make has made
# build/image.c.
cmake_minimum_required(VERSION 3.13)
include($ENV{PICO_SDK_PATH}/external/pico_sdk_import.cmake)   # from the SDK itself
project(micro_pico C CXX ASM)
pico_sdk_init()
set(CH ${CMAKE_CURRENT_LIST_DIR}/..)
add_executable(micro_pico main.c ${CH}/bench.c ${CH}/machine.c ${CH}/build/image.c)
target_include_directories(micro_pico PRIVATE ${CH})
# Main memory cut to fit the chip's SRAM (see machine.h).
target_compile_definitions(micro_pico PRIVATE MEMSIZE=73728)
# The same optimisation as the host's build.
target_compile_options(micro_pico PRIVATE -O2)
# All of it in SRAM, so that no cycle waits for the flash.
pico_set_binary_type(micro_pico copy_to_ram)
target_link_libraries(micro_pico pico_stdlib)
pico_enable_stdio_usb(micro_pico 1)
pico_enable_stdio_uart(micro_pico 0)
pico_add_extra_outputs(micro_pico)
