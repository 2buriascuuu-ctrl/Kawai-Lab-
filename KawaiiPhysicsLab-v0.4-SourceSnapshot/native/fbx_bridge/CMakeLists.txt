cmake_minimum_required(VERSION 3.21)
if(POLICY CMP0091)
  cmake_policy(SET CMP0091 NEW)
endif()
# Link the MSVC runtime statically so the native FBX helper does not require
# a separate Visual C++ Redistributable installation on the target PC.
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
project(kpl_assimp_bridge LANGUAGES CXX)

include(FetchContent)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# Build only FBX import/export to reduce build time and the final executable.
set(BUILD_SHARED_LIBS OFF CACHE BOOL "" FORCE)
set(ASSIMP_BUILD_TESTS OFF CACHE BOOL "" FORCE)
set(ASSIMP_BUILD_ASSIMP_TOOLS OFF CACHE BOOL "" FORCE)
set(ASSIMP_BUILD_SAMPLES OFF CACHE BOOL "" FORCE)
set(ASSIMP_INSTALL OFF CACHE BOOL "" FORCE)
set(ASSIMP_BUILD_ALL_IMPORTERS_BY_DEFAULT OFF CACHE BOOL "" FORCE)
set(ASSIMP_BUILD_FBX_IMPORTER ON CACHE BOOL "" FORCE)
set(ASSIMP_BUILD_GLTF_IMPORTER ON CACHE BOOL "" FORCE) # CI converts an animated skinned fixture to FBX
set(ASSIMP_BUILD_ALL_EXPORTERS_BY_DEFAULT OFF CACHE BOOL "" FORCE)
set(ASSIMP_BUILD_FBX_EXPORTER ON CACHE BOOL "" FORCE)
set(ASSIMP_NO_EXPORT OFF CACHE BOOL "" FORCE)

FetchContent_Declare(
  assimp
  GIT_REPOSITORY https://github.com/assimp/assimp.git
  GIT_TAG v6.0.6
  GIT_SHALLOW TRUE
)
FetchContent_MakeAvailable(assimp)

add_executable(kpl_assimp_bridge main.cpp)
target_link_libraries(kpl_assimp_bridge PRIVATE assimp)
target_include_directories(kpl_assimp_bridge PRIVATE ${assimp_SOURCE_DIR}/include)
if(MSVC)
  target_compile_options(kpl_assimp_bridge PRIVATE /W4 /permissive-)
else()
  target_compile_options(kpl_assimp_bridge PRIVATE -Wall -Wextra -Wpedantic)
endif()
