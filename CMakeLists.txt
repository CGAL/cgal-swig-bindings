cmake_minimum_required(VERSION 3.26...3.31) # 3.26: Python::SABIModule

project(CGAL-bindings)

# Export only what is marked with SWIG_CGAL_DLL_EXPORT (as on Windows) and
# the module init functions: smaller binaries, faster loading.
set(CMAKE_CXX_VISIBILITY_PRESET hidden)
set(CMAKE_VISIBILITY_INLINES_HIDDEN ON)

include(${CMAKE_CURRENT_SOURCE_DIR}/cmake/Modules/SWIG_CGAL_Macros.cmake)

find_package(CGAL REQUIRED OPTIONAL_COMPONENTS ImageIO)
message(STATUS "CGAL version: ${CGAL_VERSION}")
find_package(SWIG REQUIRED)
option( BUILD_PYTHON "Build Python bindings" ON )
option( BUILD_JAVA "Build Java bindings" ON )
#set it to OFF by default while it is not fully tested and thus officially supported
option( BUILD_RUBY "Build Ruby bindings" OFF )

# print version of CGAL used
if(BRANCH_BUILD)
  set(PATH2VERSION_H "${CGAL_ROOT}/Installation/include/CGAL/version.h")
else()
  set(PATH2VERSION_H "${CGAL_ROOT}/include/CGAL/version.h")
endif()
file(READ "${PATH2VERSION_H}" version_file_content)
string(REGEX MATCH "#define CGAL_VERSION_NR (10[0-9]+)" CGAL_VERSION_FOUND "${version_file_content}")
if (NOT CGAL_VERSION_FOUND)
  message(FATAL_ERROR "Cannot extract CGAL version number.")
endif()
set(CGAL_VERSION_NR  "${CMAKE_MATCH_1}")
#define CGAL_VERSION_NR 1060100920
message(STATUS "Using CGAL ${CGAL_VERSION_PUBLIC_RELEASE_VERSION} (${CGAL_VERSION_NR})")

enable_testing ()
add_custom_target (tests)
if(APPLE)
  set(CMAKE_INSTALL_RPATH "@loader_path;@loader_path/../lib;@loader_path/../../..")
  if(INSTALL_FROM_SETUP)
    # Let wheel repair resolve dependencies from the libraries used to link.
    set(CMAKE_INSTALL_RPATH_USE_LINK_PATH TRUE)
  endif()
elseif(INSTALL_FROM_SETUP)
  # Building a wheel: the shared libraries are installed next to the modules.
  set(CMAKE_INSTALL_RPATH "$ORIGIN")
else()
  set(CMAKE_INSTALL_RPATH "${CMAKE_INSTALL_PREFIX}/lib")
endif()

find_package( TBB )
if(TBB_FOUND)
  if(NOT TARGET Threads::Threads)
    find_package(Threads REQUIRED)
  endif()
  include_directories(${TBB_INCLUDE_DIRS})
  add_definitions( -DNOMINMAX -DCGAL_LINKED_WITH_TBB )
else()
  message( STATUS "NOTICE: Intel TBB was not found. Parallelism will be disabled." )
endif()


if ("${CMAKE_BUILD_TYPE}" STREQUAL "Release")
  if(CMAKE_COMPILER_IS_GNUCXX)
    message (STATUS "Release mode with g++: using -fno-strict-aliasing flags")
    set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} -fno-strict-aliasing")
  endif()
endif()

SET (UseSWIG ON)
INCLUDE(${SWIG_USE_FILE})

SET(CMAKE_SWIG_FLAGS "-I${CMAKE_CURRENT_SOURCE_DIR}")
include_directories(${CMAKE_CURRENT_SOURCE_DIR})

if (${BUILD_RUBY})
  find_package(Ruby)
  if (NOT RUBY_FOUND)
    message(WARNING "Ruby has not been found, CGAL-bindings for Ruby will not be generated.")
    SET(BUILD_RUBY OFF)
  endif()
else()
  message(STATUS "BUILD_RUBY is set to OFF: no CGAL-bindings for Ruby will be generated.")
endif()
if (${BUILD_PYTHON})
  # CGAL_PYTHON_LIMITED_API, a Py_LIMITED_API value such as 0x030B0000 (set by
  # setup.py), builds the modules for the stable ABI of that Python version.
  set(CGAL_PYTHON_LIMITED_API "" CACHE STRING "Py_LIMITED_API value of the Python modules (empty: version-specific ABI)")
  if (CGAL_PYTHON_LIMITED_API)
    find_package(Python COMPONENTS Interpreter Development.SABIModule)
  else()
    find_package(Python COMPONENTS Interpreter Development.Module)
  endif()
  if (NOT Python_FOUND)
    SET(BUILD_PYTHON OFF)
    message(WARNING "Python has not been found, CGAL-bindings for Python will not be generated.")
  endif()
else()
  message(STATUS "BUILD_PYTHON is set to OFF: no CGAL-bindings for Python will be generated.")
endif()
if (${BUILD_JAVA})
  find_package(JNI)
  if (NOT JAVA_INCLUDE_PATH)
    message(WARNING "JNI has not been found, CGAL-bindings for Java will not be generated.")
    SET(BUILD_JAVA OFF)
  endif()
else()
  message(STATUS "BUILD_JAVA is set to OFF: no CGAL-bindings for Java will be generated.")
endif()

SET (COMMON_LIBRARIES_PATH "${CMAKE_CURRENT_BINARY_DIR}/lib" CACHE PATH "Path where libraries common to all target languages are created.")

if (RUBY_FOUND)
  SET (RUBY_OUTDIR_PREFIX "${CMAKE_CURRENT_BINARY_DIR}/build-ruby" CACHE PATH "RUBY specific files output directory prefix: the CGAL directory will contain Ruby generated files and libraries.")
  LINK_DIRECTORIES("${RUBY_OUTDIR_PREFIX}/CGAL")
  message(STATUS "Found Ruby libs.")
  message(STATUS "CGAL-SWIG Ruby files and libraries will be written in ${RUBY_OUTDIR_PREFIX}/CGAL.")
endif()
if (BUILD_PYTHON)
  set (PYTHON_OUTDIR_PREFIX "${CMAKE_CURRENT_BINARY_DIR}/build-python" CACHE PATH "PYTHON specific files output directory prefix: the CGAL directory will contain Python generated files and libraries.")
  configure_file (SWIG_CGAL/files/__init__.py "${PYTHON_OUTDIR_PREFIX}/CGAL/__init__.py" @ONLY)
  if (Python_EXECUTABLE)
    file (GLOB python_files "${CMAKE_SOURCE_DIR}/examples/python/*.py")
    # exclude blocking matplotlib plotting example
    list (REMOVE_ITEM python_files ${CMAKE_SOURCE_DIR}/examples/python/polygonal_triangulation.py)
    # exclude Intel TBB dependent example
    list (REMOVE_ITEM python_files ${CMAKE_SOURCE_DIR}/examples/python/Classification_example.py)
    foreach (TESTNAME_SRC ${python_files})
      get_filename_component (TESTNAME ${TESTNAME_SRC} NAME_WE)
      add_test (NAME pythontest_${TESTNAME} COMMAND ${Python_EXECUTABLE} ${TESTNAME_SRC})
      set_tests_properties (pythontest_${TESTNAME} PROPERTIES ENVIRONMENT "PYTHONPATH=${PYTHON_OUTDIR_PREFIX};DATADIR=${CMAKE_CURRENT_SOURCE_DIR}/examples/data")
    endforeach ()
  endif()
  if (NOT DEFINED PYTHON_MODULE_PATH)
    if(Python_VERSION VERSION_LESS 3.12)
      execute_process (COMMAND ${Python_EXECUTABLE} -c "from distutils import sysconfig; print(sysconfig.get_python_lib(plat_specific=True, prefix='${CMAKE_INSTALL_PREFIX}'))"
                      OUTPUT_VARIABLE _ABS_PYTHON_MODULE_PATH
                      RESULT_VARIABLE _exit_code
                      OUTPUT_STRIP_TRAILING_WHITESPACE )

      if (NOT ${_exit_code})
        get_filename_component (_ABS_PYTHON_MODULE_PATH ${_ABS_PYTHON_MODULE_PATH} ABSOLUTE)
        file (RELATIVE_PATH _REL_PYTHON_MODULE_PATH ${CMAKE_INSTALL_PREFIX} ${_ABS_PYTHON_MODULE_PATH})
        set (PYTHON_MODULE_PATH ${_REL_PYTHON_MODULE_PATH})
      endif()
    else()
      execute_process (COMMAND ${Python_EXECUTABLE} -c "import sysconfig; print(sysconfig.get_path('platlib').removeprefix('/usr/local').removeprefix(sysconfig.get_config_var('base')).removeprefix(sysconfig.get_config_var('platbase')).removeprefix(sysconfig.get_config_var('installed_base')).removeprefix('/').removeprefix('\\\\'))"
      OUTPUT_VARIABLE PYTHON_MODULE_PATH
      RESULT_VARIABLE _exit_code
      OUTPUT_STRIP_TRAILING_WHITESPACE )
    endif()
    message(NOTICE "Python module path is ${PYTHON_MODULE_PATH}")
    if(_exit_code)
      message (SEND_ERROR "Could not run ${Python_EXECUTABLE}")
    endif ()
  endif()
  #if not, libs will be installed in python/lib64/python/CGAL instead of python/CGAL
  if(${INSTALL_FROM_SETUP})
    set (PYTHON_MODULE_PATH ".")
  endif()

  #TEMP : this part is kept in case the windows installation is broken.
  # if(NOT CMAKE_INSTALL_PREFIX_INITIALIZED_TO_DEFAULT)
  #     set(PYTHON_MODULE_PATH "${CMAKE_INSTALL_PREFIX}/python_install" CACHE PATH "Path to modules after installation")
  # else()
  #     set(PYTHON_MODULE_PATH "${Python_SITEARCH}" CACHE PATH "Path to modules after installation")
  #endif()

  install (FILES ${PYTHON_OUTDIR_PREFIX}/CGAL/__init__.py DESTINATION ${PYTHON_MODULE_PATH}/CGAL)

  LINK_DIRECTORIES("${PYTHON_OUTDIR_PREFIX}/CGAL")
  message(STATUS "Found Python libs.")
  message(STATUS "CGAL-SWIG Python files and libraries will be written in ${PYTHON_OUTDIR_PREFIX}/CGAL.")
endif()
if (BUILD_JAVA)
  SET (JAVA_OUTDIR_PREFIX "${CMAKE_CURRENT_BINARY_DIR}/build-java/" CACHE PATH "Java specific files output directory prefix: Java files in CGAL directory, libraries in lib directory.")
  SET (JAVALIBPATH "${JAVA_OUTDIR_PREFIX}/lib")
  message(STATUS "Found JNI: JNI include dirs ${JAVA_INCLUDE_PATH} ${JAVA_INCLUDE_PATH2}.")
  message(STATUS "CGAL-SWIG Java libraries and files will be respectively written in ${JAVALIBPATH} and ${JAVA_OUTDIR_PREFIX}/CGAL.")

  find_package (Java)
  if (JAVA_FOUND)
    file (GLOB java_files "${CMAKE_CURRENT_SOURCE_DIR}/examples/java/*.java")

    set (dependencies Mesh2Criteria Mesh3FacetCriteria Mesh3CellCriteria)
    set (dependencies_files)
    foreach (TESTNAME ${dependencies})
      list (APPEND dependencies_files ${CMAKE_CURRENT_SOURCE_DIR}/examples/java/${TESTNAME}.java)
    endforeach ()
    foreach (TESTNAME ${dependencies})
      list (REMOVE_ITEM java_files ${CMAKE_CURRENT_SOURCE_DIR}/examples/java/${TESTNAME}.java)
    endforeach ()

    foreach (TESTNAME_SRC ${java_files})
      get_filename_component(TESTNAME ${TESTNAME_SRC} NAME_WE)
      if(CGAL_ImageIO_FOUND OR NOT "${TESTNAME}" STREQUAL "test_surface_mesher")
        add_custom_target (javatest_${TESTNAME}
          COMMAND  ${CMAKE_COMMAND} -E env "LD_LIBRARY_PATH=${JAVALIBPATH}" "DYLD_LIBRARY_PATH=${JAVALIBPATH}" ${Java_JAVAC_EXECUTABLE} ${TESTNAME_SRC} ${dependencies_files} -d ${JAVA_OUTDIR_PREFIX}
          WORKING_DIRECTORY ${JAVA_OUTDIR_PREFIX})
        add_dependencies (tests javatest_${TESTNAME})
        add_test (NAME javatest_${TESTNAME} COMMAND ${Java_JAVA_EXECUTABLE} ${TESTNAME} WORKING_DIRECTORY ${JAVA_OUTDIR_PREFIX})
        set_tests_properties (javatest_${TESTNAME} PROPERTIES
          ENVIRONMENT "LD_LIBRARY_PATH=${JAVALIBPATH};DYLD_LIBRARY_PATH=${JAVALIBPATH}")
      endif()
    endforeach ()

    # tests load files from source dir, eg: ../data/oni.xyz
    file (COPY examples/data DESTINATION ${JAVA_OUTDIR_PREFIX}/..)

  endif ()
endif()

MESSAGE(STATUS "Now adding packages")
add_subdirectory(SWIG_CGAL/Kernel)
add_subdirectory(SWIG_CGAL/Java)
add_subdirectory(SWIG_CGAL/Triangulation_3)
add_subdirectory(SWIG_CGAL/Triangulation_2)
add_subdirectory(SWIG_CGAL/Polyhedron_3)
add_subdirectory(SWIG_CGAL/Alpha_shape_2)
add_subdirectory(SWIG_CGAL/Alpha_wrap_3)
add_subdirectory(SWIG_CGAL/Spatial_searching)
add_subdirectory(SWIG_CGAL/AABB_tree)
if (CGAL_ImageIO_FOUND)
  add_subdirectory(SWIG_CGAL/Surface_mesher)
else()
  message(STATUS "NOTICE: CGAL imageIO has not be found, few bindings will not be compiled")
endif()
add_subdirectory(SWIG_CGAL/Mesh_3)
add_subdirectory(SWIG_CGAL/Mesh_2)
add_subdirectory(SWIG_CGAL/Interpolation)
add_subdirectory(SWIG_CGAL/Convex_hull_2)
add_subdirectory(SWIG_CGAL/Convex_hull_3)
add_subdirectory(SWIG_CGAL/Voronoi_diagram_2)
add_subdirectory(SWIG_CGAL/HalfedgeDS)
add_subdirectory(SWIG_CGAL/Point_set_3)
add_subdirectory(SWIG_CGAL/Point_set_processing_3)
add_subdirectory(SWIG_CGAL/Shape_detection)
add_subdirectory(SWIG_CGAL/Classification)
add_subdirectory(SWIG_CGAL/Box_intersection_d)
add_subdirectory(SWIG_CGAL/Advancing_front_surface_reconstruction)

# No version here: the version files of Eigen 3 and Eigen 5 cannot both accept
# one version range. CGAL_Eigen3_support checks the minimum version itself
# (3.3.7 since CGAL 6.1.1), and defines CGAL::Eigen3_support only on success.
find_package(Eigen3 QUIET)
include(CGAL_Eigen3_support)
if (TARGET CGAL::Eigen3_support)
  add_subdirectory(SWIG_CGAL/Polygon_mesh_processing)
else()
  message(STATUS "Eigen 3.3.7 or later was not found, Polygon_mesh_processing bindings will not be available")
endif()

add_subdirectory(SWIG_CGAL/Polyline_simplification_2)

if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/SWIG_CGAL/User_packages/CMakeLists.txt")
  message(STATUS "Found SWIG_CGAL/User_packages/CMakeLists.txt, user packages will be built.")
  add_subdirectory(SWIG_CGAL/User_packages)
endif()
