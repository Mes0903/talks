cmake_minimum_required(VERSION 3.18)
project(four_vm_trace_app C)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS OFF)

find_package(PkgConfig REQUIRED)
pkg_check_modules(APP REQUIRED IMPORTED_TARGET wayland-client wayland-egl egl glesv2)
pkg_get_variable(PROTOCOL_DIR wayland-protocols pkgdatadir)
if(NOT PROTOCOL_DIR)
  message(FATAL_ERROR "wayland-protocols is required for stable xdg-shell")
endif()
find_program(WAYLAND_SCANNER wayland-scanner REQUIRED)

set(XDG_XML "${PROTOCOL_DIR}/stable/xdg-shell/xdg-shell.xml")
add_custom_command(OUTPUT xdg-shell-client-protocol.h
  COMMAND ${WAYLAND_SCANNER} client-header ${XDG_XML} xdg-shell-client-protocol.h DEPENDS ${XDG_XML})
add_custom_command(OUTPUT xdg-shell-protocol.c
  COMMAND ${WAYLAND_SCANNER} private-code ${XDG_XML} xdg-shell-protocol.c DEPENDS ${XDG_XML})

add_executable(trace-app trace-app.c xdg-shell-protocol.c xdg-shell-client-protocol.h)
target_include_directories(trace-app PRIVATE ${CMAKE_CURRENT_BINARY_DIR})
target_link_libraries(trace-app PRIVATE PkgConfig::APP)
target_compile_definitions(trace-app PRIVATE _POSIX_C_SOURCE=200809L)
target_compile_options(trace-app PRIVATE -Wall -Wextra -Wpedantic -Werror)


install(TARGETS trace-app RUNTIME DESTINATION bin)
