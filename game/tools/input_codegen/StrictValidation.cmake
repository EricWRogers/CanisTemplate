# Run by the standalone host-tool CTest build; no external YAML tooling needed.
file(MAKE_DIRECTORY "${WORK}")
set(prefix [=[version: 1
maps:
- id: 100
  name: Gameplay
  actions:
  - id: 101
    name: Jump
    type: Button
    bindings:
    - id: 102
      scheme: KeyboardMouse
      path: Keyboard/Space
]=])
set(source "${WORK}/input.canis")
set(header "${WORK}/InputActions.generated.hpp")
function(expect_rejected name contents diagnostic)
    file(WRITE "${source}" "${contents}")
    execute_process(COMMAND "${TOOL}" --input "${source}" --output "${header}"
        RESULT_VARIABLE status ERROR_VARIABLE error)
    if(status EQUAL 0 OR NOT error MATCHES "${diagnostic}")
        message(SEND_ERROR "${name}: expected rejection matching '${diagnostic}', got ${status}: ${error}")
    endif()
endfunction()
expect_rejected("malformed scale is not silently defaulted" "${prefix}      scale: bad\n" "scale")
expect_rejected("quoted scale is a string" "${prefix}      scale: '2'\n" "scale")
expect_rejected("out-of-range float is not silently defaulted" "${prefix}      scale: 1.0e+50\n" "scale")
expect_rejected("non-boolean invert is not silently defaulted" "${prefix}      invert: 123\n" "invert")
expect_rejected("quoted prompt flag is a string" "${prefix}      primaryPrompt: 'true'\n" "primaryPrompt")
expect_rejected("numeric icon is not coerced to a string" "${prefix}      iconOverride: 123\n" "iconOverride")
string(REPLACE "id: 101" "id: '101'" quoted_id "${prefix}")
expect_rejected("quoted ID is a string" "${quoted_id}" "id")
expect_rejected("multiple documents are not ignored" "${prefix}---\nversion: 1\nmaps: []\n" "single YAML document")

file(WRITE "${source}" "${prefix}      scale: 2.0\n      invert: Yes\n      primaryPrompt: false\n      iconOverride: '123'\n")
execute_process(COMMAND "${TOOL}" --input "${source}" --output "${header}" COMMAND_ERROR_IS_FATAL ANY)
if(NOT EXISTS "${header}")
    message(FATAL_ERROR "Valid optional values did not yield a header")
endif()
