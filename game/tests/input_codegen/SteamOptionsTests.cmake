cmake_minimum_required(VERSION 3.20)

foreach(required IN ITEMS SOURCE_ROOT TEST_DIR)
    if(NOT DEFINED ${required} OR "${${required}}" STREQUAL "")
        message(FATAL_ERROR "Pass -D${required}=... to SteamOptionsTests.cmake")
    endif()
endforeach()

file(MAKE_DIRECTORY "${TEST_DIR}")
string(RANDOM LENGTH 12 ALPHABET 0123456789abcdef run_id)
set(missing_sdk "${TEST_DIR}/missing-steamworks-sdk-${run_id}")

function(expect_steam_error web diagnostic)
    execute_process(COMMAND "${CMAKE_COMMAND}"
        -DCANIS_ENABLE_STEAM_INPUT=ON "-DCANIS_PLATFORM_WEB=${web}"
        "-DCANIS_STEAMWORKS_SDK:PATH=${missing_sdk}"
        -P "${SOURCE_ROOT}/canis/cmake/SteamInput.cmake"
        RESULT_VARIABLE result OUTPUT_VARIABLE stdout ERROR_VARIABLE stderr)
    string(FIND "${stdout}\n${stderr}" "${diagnostic}" diagnostic_at)
    if(NOT "${result}" MATCHES "^[1-9][0-9]*$" OR diagnostic_at EQUAL -1)
        message(FATAL_ERROR
            "CANIS_PLATFORM_WEB=${web}: expected failure mentioning '${diagnostic}' (${result})\n${stdout}${stderr}")
    endif()
endfunction()

expect_steam_error(ON "unavailable on web")
expect_steam_error(OFF "Set CANIS_STEAMWORKS_SDK")
