cmake_minimum_required(VERSION 3.21)
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# Keep the produced binary name in the same project settings file used by the
# runtime/editor. `gameName` is the display title; `executableName` is the
# filesystem-safe CMake target name.
set(CANIS_PROJECT_CONFIG "${CMAKE_CURRENT_SOURCE_DIR}/project_settings/project.canis" CACHE FILEPATH
  "Project settings used for this build (release builds use a staged copy)")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${CANIS_PROJECT_CONFIG}")
set(CANIS_BUILD_ASSETS_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/project/assets" CACHE PATH
  "Assets to embed in web builds")
set(CANIS_BUILD_SETTINGS_DIRECTORY "" CACHE PATH
  "Optional staged runtime settings directory to embed in web builds")
set(CANIS_EXECUTABLE_NAME "c-engine")
if(EXISTS "${CANIS_PROJECT_CONFIG}")
  file(STRINGS "${CANIS_PROJECT_CONFIG}" CANIS_EXECUTABLE_NAME_LINE
    REGEX "^[ \t]*executableName[ \t]*:")
  if(CANIS_EXECUTABLE_NAME_LINE)
    list(GET CANIS_EXECUTABLE_NAME_LINE 0 CANIS_EXECUTABLE_NAME_LINE)
    string(REGEX REPLACE "^[ \t]*executableName[ \t]*:[ \t]*" ""
      CANIS_EXECUTABLE_NAME "${CANIS_EXECUTABLE_NAME_LINE}")
    string(REGEX REPLACE "^[\"']|[\"']$" "" CANIS_EXECUTABLE_NAME "${CANIS_EXECUTABLE_NAME}")
    string(STRIP "${CANIS_EXECUTABLE_NAME}" CANIS_EXECUTABLE_NAME)
  endif()
endif()
if(CANIS_EXECUTABLE_NAME STREQUAL "" OR NOT CANIS_EXECUTABLE_NAME MATCHES "^[A-Za-z0-9_.+-]+$")
  message(FATAL_ERROR
    "project_settings/project.canis executableName must contain only letters, numbers, _, ., +, or -")
endif()
project(${CANIS_EXECUTABLE_NAME})
option(BUILD_TESTING "Build engine and generator tests" OFF)
include(CTest)
set(ASSETS_DIR_NAME assets)
set(PROJECT_SETTINGS_DIR_NAME project_settings)

set(CANIS_PLATFORM_WEB OFF)
if(CMAKE_SYSTEM_NAME STREQUAL "Emscripten")
  set(CANIS_PLATFORM_WEB ON)
endif()

set(CANIS_DEFAULT_EDITOR ON)
if(CANIS_PLATFORM_WEB)
  set(CANIS_DEFAULT_EDITOR OFF)
endif()
option(CANIS_ENABLE_EDITOR "Build editor support" ${CANIS_DEFAULT_EDITOR})

if(CANIS_PLATFORM_WEB AND CANIS_ENABLE_EDITOR)
  message(WARNING "Web builds do not support the editor runtime. Disabling CANIS_ENABLE_EDITOR.")
  set(CANIS_ENABLE_EDITOR OFF CACHE BOOL "Build editor support" FORCE)
endif()

set(CANIS_EDITOR_DEFINE 0)
if(CANIS_ENABLE_EDITOR)
  set(CANIS_EDITOR_DEFINE 1)
endif()

set(CANIS_DESKTOP_RUNTIME_OUTPUT_DIRECTORY "${CMAKE_SOURCE_DIR}/project" CACHE PATH
  "Desktop executable and runtime-library output directory")
set(CANIS_WEB_EXPORT_DIRECTORY "${CMAKE_BINARY_DIR}/web")

if(CANIS_PLATFORM_WEB)
  set(CANIS_RUNTIME_OUTPUT_DIRECTORY "${CANIS_WEB_EXPORT_DIRECTORY}")
else()
  set(CANIS_RUNTIME_OUTPUT_DIRECTORY "${CANIS_DESKTOP_RUNTIME_OUTPUT_DIRECTORY}")
endif()

set(CMAKE_RUNTIME_OUTPUT_DIRECTORY "${CANIS_RUNTIME_OUTPUT_DIRECTORY}")

# Only builds of the local project should update the checked-in launch profile.
if(NOT CANIS_PLATFORM_WEB AND
   CANIS_PROJECT_CONFIG STREQUAL "${CMAKE_SOURCE_DIR}/project_settings/project.canis" AND
   CANIS_RUNTIME_OUTPUT_DIRECTORY STREQUAL "${CMAKE_SOURCE_DIR}/project")
  include(cmake/SyncMcpProfile.cmake)
  if(BUILD_TESTING)
    add_test(NAME McpProfileSync COMMAND "${CMAKE_COMMAND}" -P
      "${CMAKE_SOURCE_DIR}/cmake/TestMcpProfile.cmake")
  endif()
  canis_sync_mcp_profile("${CMAKE_SOURCE_DIR}/canis-mcp.json" "${CANIS_EXECUTABLE_NAME}")
endif()

if (CMAKE_CXX_COMPILER_ID STREQUAL "GNU")
  add_compile_options(-fno-gnu-unique)
endif()

if (MINGW AND CMAKE_CXX_COMPILER_ID STREQUAL "GNU")
  # MinGW's default COFF object format can run out of sections on large TUs.
  # -Wa,-mbig-obj raises the limit, and -O2 matches the workaround needed to
  # avoid the related string-table overflow on very large generated objects.
  add_compile_options(-Wa,-mbig-obj -O2)
endif()

find_program(CCACHE_PROGRAM ccache)
if (CCACHE_PROGRAM)
  message(STATUS "Using ccache: ${CCACHE_PROGRAM}")
  set(CMAKE_CXX_COMPILER_LAUNCHER "${CCACHE_PROGRAM}")
  set(CMAKE_C_COMPILER_LAUNCHER  "${CCACHE_PROGRAM}")
else()
    message(STATUS "ccache not found")
endif()

if (NOT APPLE AND NOT WIN32 AND CMAKE_C_COMPILER_ID MATCHES "Clang|GNU")
  find_program(MOLD_LINKER mold)
  find_program(LLD_LINKER  ld.lld)

  if (MOLD_LINKER)
    message(STATUS "Using mold linker: ${MOLD_LINKER}")
    add_link_options(-fuse-ld=mold)
  elseif (LLD_LINKER)
    message(STATUS "Using lld linker: ${LLD_LINKER}")
    add_link_options(-fuse-ld=lld)
  else()
    message(STATUS "No mold/lld found; using default linker")
  endif()
endif()

#if (CMAKE_CXX_COMPILER_ID MATCHES "Clang|GNU")
#  add_link_options(-fuse-ld=lld -Wl,--gc-sections)
#  add_compile_options(-ffunction-sections -fdata-sections)
#endif()
#string(APPEND CMAKE_CXX_FLAGS_DEBUG " -gsplit-dwarf")

if(NOT CANIS_PLATFORM_WEB)
  # GameCode is a shared library on desktop, so all linked static libraries
  # must be compiled as position-independent code.
  set(CMAKE_POSITION_INDEPENDENT_CODE ON)
endif()

#set(SDLSHADERCROSS_VENDORED     ON)
#set(SDLSHADERCROSS_DXC          ON)
#set(SDLSHADERCROSS_DXC OFF CACHE BOOL "")
#set(SDL_GPU_ENABLE_SPIRV_CROSS  ON CACHE BOOL "")
#set(SDL_GPU_ENABLE_SHADERCROSS  ON CACHE BOOL "")
set(SDL_OPENGLES ON CACHE BOOL "" FORCE)
set(SDL_TEST_LIBRARY OFF CACHE BOOL "" FORCE)
if(CANIS_PLATFORM_WEB)
  set(SDL_SHARED OFF CACHE BOOL "" FORCE)
  set(SDL_STATIC ON CACHE BOOL "" FORCE)
else()
  # Use the static SDL build on desktop so the runtime doesn't depend on
  # a separate SDL3 DLL being replaced while the app is running.
  set(SDL_SHARED OFF CACHE BOOL "" FORCE)
  set(SDL_STATIC ON CACHE BOOL "" FORCE)
endif()

set(glew-cmake_BUILD_SHARED         FALSE)
set(glew-cmake_BUILD_STATIC         TRUE)

if( NOT ${CMAKE_SYSTEM_NAME} MATCHES "Emscripten")
add_subdirectory(external/GL)
endif()

add_subdirectory(external/SDL)
set(SDLNET_SAMPLES OFF CACHE BOOL "" FORCE)
set(SDLNET_INSTALL OFF CACHE BOOL "" FORCE)
set(BUILD_SHARED_LIBS OFF)
add_subdirectory(external/SDL_net)
add_subdirectory(external/stb)

# imgui
set(IMGUI_PATH  "external/imgui")
file(GLOB IMGUI_SOURCES ${IMGUI_PATH}/*.cpp ${IMGUI_PATH}/backends/imgui_impl_opengl3.cpp ${IMGUI_PATH}/backends/imgui_impl_sdl3.cpp ${IMGUI_PATH}/backends/imgui_impl_sdlgpu3.cpp ${IMGUI_PATH}/misc/cpp/imgui_stdlib.cpp)
file(GLOB IMGUI_HEADERS ${IMGUI_PATH}/*.h ${IMGUI_PATH}/backends/imgui_impl_opengl3.h ${IMGUI_PATH}/backends/imgui_impl_sdl3.h ${IMGUI_PATH}/backends/imgui_impl_sdlgpu3.h ${IMGUI_PATH}/misc/cpp/imgui_stdlib.h)
add_library("imgui" STATIC ${IMGUI_SOURCES})
target_include_directories("imgui" PUBLIC ${IMGUI_PATH} ${IMGUI_PATH}/backends/ ${IMGUI_PATH}/misc/cpp/)
target_link_libraries("imgui" PRIVATE SDL3::SDL3)

if(CANIS_ENABLE_EDITOR)
  # imguizmo
  set(IMGUIZMO_PATH "external/imguizmo")
  file(GLOB IMGUIZMO_SOURCES ${IMGUIZMO_PATH}/*.cpp)
  file(GLOB IMGUIZMO_HEADERS ${IMGUIZMO_PATH}/*.h)
  add_library("imguizmo" STATIC ${IMGUIZMO_SOURCES})
  target_include_directories("imguizmo" PUBLIC ${IMGUIZMO_PATH})
  target_link_libraries("imguizmo" PRIVATE "imgui" SDL3::SDL3)
endif()

# yaml-cpp
set(YAML_CPP_BUILD_TOOLS OFF CACHE BOOL "Disable yaml-cpp tools" FORCE)
set(YAML_CPP_BUILD_TESTS OFF CACHE BOOL "Disable yaml-cpp tests" FORCE)
set(YAML_BUILD_SHARED_LIBS OFF CACHE BOOL "Disable shared libs" FORCE)
add_subdirectory(external/yaml-cpp)

# glm
add_subdirectory(external/glm)

# Jolt Physics
if(APPLE)
  # Keep Intel macOS packages compatible with the Catalina-era CPU baseline.
  foreach(feature AVX AVX2 AVX512 LZCNT TZCNT F16C FMADD)
    set(USE_${feature} OFF CACHE BOOL "" FORCE)
  endforeach()
endif()
set(ENABLE_ALL_WARNINGS OFF CACHE BOOL "" FORCE)
set(OVERRIDE_CXX_FLAGS OFF CACHE BOOL "" FORCE)
set(INTERPROCEDURAL_OPTIMIZATION OFF CACHE BOOL "" FORCE)
set(DEBUG_RENDERER_IN_DEBUG_AND_RELEASE OFF CACHE BOOL "" FORCE)
set(PROFILER_IN_DEBUG_AND_RELEASE OFF CACHE BOOL "" FORCE)
set(ENABLE_OBJECT_STREAM OFF CACHE BOOL "" FORCE)
set(ENABLE_INSTALL OFF CACHE BOOL "" FORCE)
set(JPH_USE_DX12 OFF CACHE BOOL "" FORCE)
set(JPH_USE_VK OFF CACHE BOOL "" FORCE)
set(JPH_USE_MTL OFF CACHE BOOL "" FORCE)
set(JPH_USE_CPU_COMPUTE OFF CACHE BOOL "" FORCE)
set(GENERATE_DEBUG_SYMBOLS OFF CACHE BOOL "" FORCE)
set(FLOATING_POINT_EXCEPTIONS_ENABLED OFF CACHE BOOL "" FORCE)

set(JPH_USE_DXC OFF CACHE BOOL "" FORCE)

set(JOLT_BUILD_DIR "${CMAKE_SOURCE_DIR}/external/JoltPhysics/Build")

if (EXISTS "${JOLT_BUILD_DIR}/CMakeLists.txt")
  add_subdirectory(external/JoltPhysics/Build EXCLUDE_FROM_ALL)
else()
  message(FATAL_ERROR
    "JoltPhysics submodule is not initialized. "
    "Run: git submodule update --init --recursive external/JoltPhysics")
endif()

# FreeType
set(FREETYPE_SUBMODULE_DIR "${CMAKE_SOURCE_DIR}/external/freetype")
if (EXISTS "${FREETYPE_SUBMODULE_DIR}/CMakeLists.txt")
  # Keep the vendored FreeType build deterministic across platforms by
  # disabling optional host-discovered dependencies we don't need.
  set(FT_DISABLE_ZLIB ON CACHE BOOL "Disable FreeType zlib support" FORCE)
  set(FT_DISABLE_BZIP2 ON CACHE BOOL "Disable FreeType bzip2 support" FORCE)
  set(FT_DISABLE_PNG ON CACHE BOOL "Disable FreeType PNG support" FORCE)
  set(FT_DISABLE_HARFBUZZ ON CACHE BOOL "Disable FreeType HarfBuzz support" FORCE)
  set(FT_DISABLE_BROTLI ON CACHE BOOL "Disable FreeType Brotli support" FORCE)
  add_subdirectory(external/freetype EXCLUDE_FROM_ALL)
  if (NOT TARGET Freetype::Freetype)
    add_library(Freetype::Freetype ALIAS freetype)
  endif()
  if (CANIS_PLATFORM_WEB)
    # FreeType treats Emscripten as UNIX and picks its mmap/open-based stream
    # backend, which doesn't configure cleanly here. Use the portable stdio
    # backend for web builds instead.
    get_target_property(FREETYPE_SOURCES freetype SOURCES)
    list(REMOVE_ITEM FREETYPE_SOURCES
      "builds/unix/ftsystem.c"
      "${FREETYPE_SUBMODULE_DIR}/builds/unix/ftsystem.c"
      "src/base/ftsystem.c"
      "${FREETYPE_SUBMODULE_DIR}/src/base/ftsystem.c")
    list(APPEND FREETYPE_SOURCES "${FREETYPE_SUBMODULE_DIR}/src/base/ftsystem.c")
    set_property(TARGET freetype PROPERTY SOURCES "${FREETYPE_SOURCES}")
  endif()
else()
  message(FATAL_ERROR
    "FreeType submodule is not initialized. "
    "Run: git submodule update --init --recursive external/freetype")
endif()

# Jolt's CMake sets C++17 globally; restore project requirement.
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

add_subdirectory(canis)
add_subdirectory(game)

if(MINGW)
  get_filename_component(CANIS_COMPILER_DIRECTORY "${CMAKE_CXX_COMPILER}" DIRECTORY)
  foreach(runtime libgcc_s_seh-1.dll libstdc++-6.dll libwinpthread-1.dll)
    execute_process(COMMAND "${CMAKE_CXX_COMPILER}" "-print-file-name=${runtime}"
      OUTPUT_VARIABLE runtime_path OUTPUT_STRIP_TRAILING_WHITESPACE COMMAND_ERROR_IS_FATAL ANY)
    if(NOT IS_ABSOLUTE "${runtime_path}")
      set(runtime_path "${CANIS_COMPILER_DIRECTORY}/${runtime}")
    endif()
    if(NOT EXISTS "${runtime_path}")
      message(FATAL_ERROR "Cannot locate MinGW runtime ${runtime} using ${CMAKE_CXX_COMPILER}")
    endif()
    list(APPEND CANIS_MINGW_RUNTIME_DLLS "${runtime_path}")
  endforeach()
  add_custom_target(CanisMinGWRuntime ALL COMMAND ${CMAKE_COMMAND} -E copy_if_different
    ${CANIS_MINGW_RUNTIME_DLLS} "$<TARGET_FILE_DIR:${PROJECT_NAME}>" VERBATIM)
  add_dependencies(${PROJECT_NAME} CanisMinGWRuntime)
endif()

if(NOT CANIS_PLATFORM_WEB)
  # The desktop runtime loads GameCode dynamically, so linking alone does not
  # ensure that building the executable also builds its gameplay scripts.
  add_dependencies(${PROJECT_NAME} GameCode)

  if(CANIS_ENABLE_MCP AND BUILD_TESTING)
    add_custom_target(CanisMcpDesktop DEPENDS ${PROJECT_NAME} CanisMcpTransportFixture)
  endif()

  if(WIN32 AND CANIS_ENABLE_MCP)
    # App.cpp looks for libGameCode.dll with either compiler.
    set_target_properties(GameCode PROPERTIES PREFIX "lib")
    if(MSVC)
      set_target_properties(CanisEngine GameCode PROPERTIES WINDOWS_EXPORT_ALL_SYMBOLS ON)
      target_compile_options(CanisEngine PUBLIC /bigobj /utf-8)
      target_compile_definitions(CanisEngine PUBLIC NOMINMAX)
    endif()
  endif()

  # Keep the desktop executable and its libraries relocatable.
  set(CANIS_LIBRARY_ORIGIN "$ORIGIN")
  if(APPLE)
    set(CANIS_LIBRARY_ORIGIN "@loader_path;@loader_path/../Frameworks")
  endif()
  set_target_properties(${PROJECT_NAME} CanisEngine GameCode PROPERTIES
    BUILD_RPATH "${CANIS_LIBRARY_ORIGIN}"
    BUILD_RPATH_USE_ORIGIN TRUE
    INSTALL_RPATH "${CANIS_LIBRARY_ORIGIN}"
    BUILD_WITH_INSTALL_RPATH TRUE)
endif()

if(CANIS_PLATFORM_WEB)
  target_link_libraries(${PROJECT_NAME} PRIVATE GameCode)
endif()

# Instrument engine and its consumers, while leaving third-party libraries unchanged.
option(CANIS_ENABLE_SANITIZERS "Enable address/undefined behavior checks for Canis and gameplay" OFF)
if(CANIS_ENABLE_SANITIZERS)
  if(CANIS_PLATFORM_WEB OR NOT CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
    message(FATAL_ERROR "Canis sanitizers require a native GCC/Clang build")
  endif()
  target_compile_options(CanisEngine PUBLIC -fsanitize=address,undefined -fno-omit-frame-pointer)
  target_link_options(CanisEngine PUBLIC -fsanitize=address,undefined)
  # Jolt is built without C++ RTTI; instrument its bridge except vptr checks.
  set_property(SOURCE "${CMAKE_SOURCE_DIR}/canis/src/ECS/Systems/JoltPhysics3DSystem.cpp"
    "${CMAKE_SOURCE_DIR}/canis/src/ECS/Systems/MeshRenderer3DSystem.cpp"
    DIRECTORY "${CMAKE_SOURCE_DIR}/canis" APPEND PROPERTY COMPILE_OPTIONS -fno-sanitize=vptr)
endif()
