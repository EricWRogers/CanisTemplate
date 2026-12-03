function(bundle_steam_linux_dependencies package executable)
  find_program(patchelf patchelf REQUIRED)
  file(GLOB libraries "${package}/*.so*")
  file(GET_RUNTIME_DEPENDENCIES
    EXECUTABLES "${package}/${executable}" LIBRARIES ${libraries}
    RESOLVED_DEPENDENCIES_VAR dependencies UNRESOLVED_DEPENDENCIES_VAR missing
    PRE_EXCLUDE_REGEXES
      # Keep libc, the C++ runtime and GPU drivers owned by the platform/Steam Runtime.
      # Bundling an older libstdc++ can prevent newer host Mesa drivers from loading.
      "^linux-vdso" "^ld-linux" "^lib(c|m|pthread|dl|rt|resolv|util|anl|nss_[^.]+)\\.so"
      "^lib(stdc\\+\\+|gcc_s)\\.so"
      "^lib(GL|EGL|GLES|OpenGL|GLX|GLdispatch|vulkan|drm|gbm|glapi)"
  )
  if(missing)
    message(FATAL_ERROR "Steam package has unresolved libraries: ${missing}")
  endif()
  foreach(dependency IN LISTS dependencies)
    get_filename_component(filename "${dependency}" NAME)
    if(NOT EXISTS "${package}/${filename}")
      file(COPY_FILE "${dependency}" "${package}/${filename}")
    endif()
  endforeach()
  # Patch the executable, dynamically loaded GameCode, and all bundled libraries.
  file(GLOB libraries "${package}/*.so*")
  foreach(binary "${package}/${executable}" ${libraries})
    execute_process(COMMAND "${patchelf}" --set-rpath "$ORIGIN" "${binary}" COMMAND_ERROR_IS_FATAL ANY)
  endforeach()
endfunction()

function(steam_release_zip package name version cache out)
  string(REGEX REPLACE "[^A-Za-z0-9_.+-]" "_" version "${version}")
  set(archive "${cache}/${name}-${CMAKE_HOST_SYSTEM_NAME}-v${version}.zip")
  file(GLOB entries RELATIVE "${package}" "${package}/*")
  execute_process(COMMAND "${CMAKE_COMMAND}" -E tar cf "${archive}" --format=zip -- ${entries}
    WORKING_DIRECTORY "${package}" COMMAND_ERROR_IS_FATAL ANY)
  set(${out} "${archive}" PARENT_SCOPE)
endfunction()
