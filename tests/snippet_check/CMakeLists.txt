cmake_minimum_required(VERSION 3.16)
project(flecs_skills_snippet_check LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

option(FLECS_PREBUILT_INCLUDE "Path to prebuilt Flecs v4.2.0 include dir" "")
option(FLECS_PREBUILT_LIB "Path to prebuilt flecs_static library" "")

add_executable(snippet_check snippets.cpp)

if(FLECS_PREBUILT_INCLUDE AND FLECS_PREBUILT_LIB)
    target_include_directories(snippet_check PRIVATE "${FLECS_PREBUILT_INCLUDE}")
    target_link_libraries(snippet_check PRIVATE "${FLECS_PREBUILT_LIB}")
    target_compile_definitions(snippet_check PRIVATE
        flecs_STATIC
        FLECS_CREATE_MEMBER_ENTITIES
        FLECS_SCRIPT_MATH
    )
    if(WIN32)
        target_link_libraries(snippet_check PRIVATE wsock32 ws2_32 dbghelp)
    elseif(UNIX)
        target_link_libraries(snippet_check PRIVATE pthread)
    endif()
else()
    include(FetchContent)
    set(FLECS_STATIC ON CACHE BOOL "" FORCE)
    set(FLECS_SHARED OFF CACHE BOOL "" FORCE)
    set(FLECS_TESTS OFF CACHE BOOL "" FORCE)
    FetchContent_Declare(
        flecs
        GIT_REPOSITORY https://github.com/SanderMertens/flecs.git
        GIT_TAG v4.2.0
        GIT_SHALLOW TRUE
    )
    FetchContent_MakeAvailable(flecs)
    target_compile_definitions(flecs_static PUBLIC
        FLECS_CREATE_MEMBER_ENTITIES
        FLECS_SCRIPT_MATH
    )
    target_link_libraries(snippet_check PRIVATE flecs::flecs_static)
endif()

if(MSVC)
    target_compile_options(snippet_check PRIVATE /EHsc /utf-8 /W3)
else()
    target_compile_options(snippet_check PRIVATE -Wall -Wextra -Wno-unused-parameter)
endif()

enable_testing()
add_test(NAME flecs_v420_snippet_check COMMAND snippet_check)
