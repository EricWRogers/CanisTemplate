# A compiler target can change the architecture without setting CMAKE_CROSSCOMPILING.
option(CANIS_INPUT_CODEGEN_HOST_BUILD "Build input codegen in a separate native CMake build" OFF)
set(CANIS_INPUT_CODEGEN_HOST_CXX "" CACHE FILEPATH "Optional C++ compiler for the separate input codegen host build")
if(CMAKE_CROSSCOMPILING OR CMAKE_CXX_COMPILER_TARGET OR CANIS_INPUT_CODEGEN_HOST_BUILD)
    set(INPUT_HOST_COMPILER_ARG)
    if(CANIS_INPUT_CODEGEN_HOST_CXX)
        set(INPUT_HOST_COMPILER_ARG "-DCMAKE_CXX_COMPILER:FILEPATH=${CANIS_INPUT_CODEGEN_HOST_CXX}")
    endif()
    include(ExternalProject)
    set(INPUT_HOST_ROOT "${CMAKE_CURRENT_BINARY_DIR}/input-codegen-host")
    if(CMAKE_HOST_WIN32)
        set(INPUT_HOST_SUFFIX ".exe")
    else()
        set(INPUT_HOST_SUFFIX "")
    endif()
    set(INPUT_CODEGEN "${INPUT_HOST_ROOT}/bin/CanisInputCodegen${INPUT_HOST_SUFFIX}")
    ExternalProject_Add(CanisInputCodegenHost
        SOURCE_DIR "${CMAKE_CURRENT_SOURCE_DIR}/tools/input_codegen"
        BINARY_DIR "${INPUT_HOST_ROOT}/build"
        CONFIGURE_COMMAND "${CMAKE_COMMAND}" -E env --unset=CC --unset=CXX
            --unset=CXXFLAGS --unset=LDFLAGS
            --unset=CMAKE_TOOLCHAIN_FILE --unset=CMAKE_GENERATOR
            --unset=CMAKE_GENERATOR_PLATFORM --unset=CMAKE_GENERATOR_TOOLSET --unset=CMAKE_GENERATOR_INSTANCE
            "${CMAKE_COMMAND}" -S <SOURCE_DIR> -B <BINARY_DIR>
            -DCMAKE_BUILD_TYPE:STRING=Release ${INPUT_HOST_COMPILER_ARG}
            "-DCMAKE_RUNTIME_OUTPUT_DIRECTORY_RELEASE:PATH=${INPUT_HOST_ROOT}/bin"
        BUILD_COMMAND "${CMAKE_COMMAND}" --build <BINARY_DIR> --config Release --target CanisInputCodegen
        BUILD_ALWAYS ON
        BUILD_BYPRODUCTS "${INPUT_CODEGEN}"
        INSTALL_COMMAND "")
    set(INPUT_CODEGEN_DEPENDS CanisInputCodegenHost "${INPUT_CODEGEN}")
else()
    add_subdirectory(tools/input_codegen)
    set(INPUT_CODEGEN "$<TARGET_FILE:CanisInputCodegen>")
    set(INPUT_CODEGEN_DEPENDS CanisInputCodegen)
endif()

set(INPUT_GENERATED_DIR "${CMAKE_CURRENT_BINARY_DIR}/generated")
set(INPUT_HEADER "${INPUT_GENERATED_DIR}/InputActions.generated.hpp")
set(INPUT_STAMP "${INPUT_GENERATED_DIR}/input-actions.stamp")
set(INPUT_DEPFILE "${INPUT_GENERATED_DIR}/input-actions.d")
set(INPUT_STAGED_ASSETS "${INPUT_GENERATED_DIR}/input-assets")
set(INPUT_STEAM_DIR "${INPUT_GENERATED_DIR}/steam")
set(INPUT_ASSET "${INPUT_GENERATED_DIR}/test-input.canis")
set(INPUT_STEAM_CONFIG "${CMAKE_SOURCE_DIR}/project_settings/steam/configurations.canis")

add_custom_command(OUTPUT "${INPUT_STAMP}" "${INPUT_STAGED_ASSETS}"
    BYPRODUCTS "${INPUT_HEADER}" "${INPUT_ASSET}"
        "${INPUT_STEAM_DIR}/input_manifest.vdf" "${INPUT_STEAM_DIR}/game_actions.vdf"
    COMMAND "${CMAKE_COMMAND}" -E make_directory "${INPUT_GENERATED_DIR}"
    COMMAND "${INPUT_CODEGEN}"
        --project-config "${CANIS_PROJECT_CONFIG}" --source-root "${CMAKE_SOURCE_DIR}"
        --output "${INPUT_HEADER}" --steam-dir "${INPUT_STEAM_DIR}"
        --configurations "${INPUT_STEAM_CONFIG}" --stage-dir "${INPUT_STAGED_ASSETS}"
        --test-input "${INPUT_ASSET}" --depfile "${INPUT_DEPFILE}" --dep-target "${INPUT_STAMP}"
    COMMAND "${CMAKE_COMMAND}" -E copy_directory "${INPUT_STEAM_DIR}" "${CMAKE_RUNTIME_OUTPUT_DIRECTORY}/project_settings/steam"
    COMMAND "${CMAKE_COMMAND}" -E copy_directory "${INPUT_STAGED_ASSETS}" "${CMAKE_RUNTIME_OUTPUT_DIRECTORY}"
    COMMAND "${CMAKE_COMMAND}" -E touch "${INPUT_STAMP}"
    DEPENDS ${INPUT_CODEGEN_DEPENDS} "${CANIS_PROJECT_CONFIG}" "${INPUT_STEAM_CONFIG}"
    DEPFILE "${INPUT_DEPFILE}"
    COMMENT "Generating input actions and Steam Input manifests"
    VERBATIM)
add_custom_target(GenerateInputActions DEPENDS "${INPUT_STAMP}" "${INPUT_STAGED_ASSETS}")

if(BUILD_TESTING AND NOT CANIS_PLATFORM_WEB)
    add_test(NAME InputActionsGeneratorTests COMMAND "${CMAKE_COMMAND}"
        "-DINPUT_CODEGEN=${INPUT_CODEGEN}" "-DSOURCE_ROOT=${CMAKE_SOURCE_DIR}"
        "-DTEST_DIR=${CMAKE_CURRENT_BINARY_DIR}/input-generator-tests"
        -P "${CMAKE_CURRENT_SOURCE_DIR}/tests/input_codegen/GeneratorTests.cmake")
    add_test(NAME InputActionsSteamOptionsTests COMMAND "${CMAKE_COMMAND}"
        "-DSOURCE_ROOT=${CMAKE_SOURCE_DIR}" "-DTEST_DIR=${CMAKE_CURRENT_BINARY_DIR}/input-steam-options-tests"
        -P "${CMAKE_CURRENT_SOURCE_DIR}/tests/input_codegen/SteamOptionsTests.cmake")
endif()

if(CANIS_PLATFORM_WEB)
    # The staged directory layout matches the project's inputAsset path.
    target_link_options(${PROJECT_NAME} PRIVATE "SHELL:--preload-file \"${INPUT_STAGED_ASSETS}@/\"")
    set_property(TARGET ${PROJECT_NAME} APPEND PROPERTY LINK_DEPENDS "${INPUT_STAMP}")
    add_dependencies(${PROJECT_NAME} GenerateInputActions)
endif()
