# The programs of chapter 12 on a Pico 2 W's real PIO: make firmware (in
# the chapter folder) builds build/pico-<platform>/pio_micro.uf2.
cmake_minimum_required(VERSION 3.13)
include($ENV{PICO_SDK_PATH}/external/pico_sdk_import.cmake)   # from the SDK itself
project(pio_micro C CXX ASM)
pico_sdk_init()
add_executable(pio_micro main.c)
pico_generate_pio_header(pio_micro ${CMAKE_CURRENT_LIST_DIR}/../programs/multiply.pio)
pico_generate_pio_header(pio_micro ${CMAKE_CURRENT_LIST_DIR}/../programs/stream.pio)
target_link_libraries(pio_micro pico_stdlib hardware_pio)
pico_enable_stdio_usb(pio_micro 1)
pico_enable_stdio_uart(pio_micro 0)
pico_add_extra_outputs(pio_micro)
