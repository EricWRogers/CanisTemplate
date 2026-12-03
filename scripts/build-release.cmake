cmake_minimum_required(VERSION 3.25)
# Cross-platform editor release entry point. Options are -D variables before -P.
get_filename_component(ROOT "${CMAKE_CURRENT_LIST_DIR}/.." ABSOLUTE)
include("${CMAKE_CURRENT_LIST_DIR}/release/BuildRelease.cmake")
