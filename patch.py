from pathlib import Path
from typing import List
from patch_utils import *

with open('Version.txt', 'r') as f:
    data = f.readlines()
    version_major = int(data[0].split('=')[1])
    version_minor = int(data[1].split('=')[1])
newer_than_v9_12 = (version_major, version_minor) >= (9, 12)
newer_than_v9_13 = (version_major, version_minor) >= (9, 13)
newer_than_v9_15 = (version_major, version_minor) >= (9, 15)

additions: List[Addition] = []
replacements: List[Addition] = []

# add the USE_SIRIUS configuration flag in CMakeLists.txt
additions.append(Addition(
    Path.cwd()/'CMakeLists.txt',
    '''option(USE_CPLEX "Use the CPLEX solver" OFF)
message(STATUS "CPLEX support: ${USE_CPLEX}")

''',
    '''option(USE_SIRIUS "Build and use SIRIUS interface" OFF)
message(STATUS "SIRIUS support: ${USE_SIRIUS}")

'''))

# add the USE_SIRIUS configuration flag in cpp.cmake

additions.append(
    Addition(
        Path.cwd()/'cmake'/'cpp.cmake',
        '  ${SCIP_DEPS}\n' if newer_than_v9_12 else '  $<$<BOOL:${USE_SCIP}>:libscip>\n',
        '  $<$<BOOL:${USE_SIRIUS}>:sirius_solver>\n'))
additions.append(Addition(
    Path.cwd()/'cmake'/'cpp.cmake',
    '''
if(USE_CPLEX)
  list(APPEND OR_TOOLS_COMPILE_DEFINITIONS "USE_CPLEX")
endif()
''',
    '''
if(USE_SIRIUS)
  list(APPEND OR_TOOLS_COMPILE_DEFINITIONS "USE_SIRIUS")
endif()
'''))

# add the USE_SIRIUS configuration flag in deps.cmake
lookup = '''
if(USE_CPLEX)
  if(NOT TARGET CPLEX::CPLEX)
    find_package(CPLEX REQUIRED)
  endif()
endif()
''' if newer_than_v9_13 else '''
if(USE_CPLEX)
  find_package(CPLEX REQUIRED)
endif()
'''
additions.append(Addition(
    Path.cwd()/'cmake'/'system_deps.cmake',
    lookup,
    '''
#add SIRIUS
if (USE_SIRIUS)
  include(cmake_patches/sirius.cmake)
  if(POLICY CMP0074)
    cmake_policy(SET CMP0074 NEW)
  endif()
  find_package(sirius_solver CONFIG REQUIRED)
endif(USE_SIRIUS)
'''))

# add the USE_SIRIUS configuration flag in ortoolsConfig.cmake.in
lookup = '''
if(@USE_SCIP@)
  if(NOT TARGET SCIP::libscip)
    find_dependency(SCIP REQUIRED)
  endif()
endif()
''' if newer_than_v9_13 else '''
if(@USE_SCIP@)
  if(NOT TARGET libscip)
    find_dependency(SCIP REQUIRED)
  endif()
endif()
'''
additions.append(Addition(
    Path.cwd()/'cmake'/'ortoolsConfig.cmake.in',
    lookup,
    '''
if(@USE_SIRIUS@)
  if(POLICY CMP0074)
	  cmake_policy(SET CMP0074 NEW)
	endif()
  if(NOT sirius_solver_FOUND AND NOT TARGET sirius_solver)
    find_dependency(sirius_solver REQUIRED ${CONFIG_FLAG})
  endif()
endif()
'''))

additions.append(Addition(
    Path.cwd()/'examples'/'java'/'LinearProgramming.java',
    '''    runLinearProgrammingExample("CLP", false);
''',
    '''    System.out.println("---- Linear programming example with Sirius ----");
    runLinearProgrammingExample("SIRIUS_LP", false);
'''))

additions.append(Addition(
    Path.cwd()/'examples'/'python'/'linear_programming.py',
    '    RunLinearExampleCppStyleAPI("XPRESS_LP")\n',
    '    RunLinearExampleCppStyleAPI("SIRIUS_LP")\n'))

# add the USE_SIRIUS configuration flag in ortools/linear_solver/CMakeLists.txt
lookup = '  $<$<BOOL:${USE_SCIP}>:SCIP::libscip>\n' if newer_than_v9_13 else '  $<$<BOOL:${USE_SCIP}>:libscip>\n'
additions.append(Addition(
    Path.cwd()/'ortools'/'linear_solver'/'CMakeLists.txt',
    lookup,
    '  $<$<BOOL:${USE_SIRIUS}>:sirius_solver>\n'))

additions.append(Addition(
    Path.cwd() / 'ortools' / 'linear_solver' / 'CMakeLists.txt',
    '''if(USE_XPRESS)
  list(APPEND _SRCS xpress_interface.cc)
endif()
''',
    '''
if(USE_SIRIUS)
  list(APPEND _SRCS sirius_interface.cc)
endif()
'''
))

additions.append(Addition(
    Path.cwd()/'ortools'/'linear_solver'/'CMakeLists.txt',
    '''  add_test(NAME cxx_unittests_xpress_interface COMMAND test_xprs_interface)
''',
    '''  endif()

  if (USE_SIRIUS)
    add_executable(test_sirius_interface sirius_interface_test.cc)
    target_compile_features(test_sirius_interface PRIVATE cxx_std_17)
    target_link_libraries(test_sirius_interface PRIVATE ortools::ortools GTest::gtest_main)

    add_test(NAME cxx_unittests_sirius_interface COMMAND test_sirius_interface)
'''))

# add the SIRIUS support in ortools/linear_solver/linear_solver.cc & .h

additions.append(Addition(
    Path.cwd()/'ortools'/'linear_solver'/'linear_solver.cc',
    '''case MPModelRequest::CPLEX_LINEAR_PROGRAMMING:
      return false;
''',
    '''#ifdef USE_SIRIUS
    case MPModelRequest::SIRIUS_LINEAR_PROGRAMMING:
      return false;
#endif
'''))
additions.append(Addition(
    Path.cwd()/'ortools'/'linear_solver'/'linear_solver.cc',
    '''case MPModelRequest::CPLEX_MIXED_INTEGER_PROGRAMMING:
      return true;
''',
    '''#ifdef USE_SIRIUS
    case MPModelRequest::SIRIUS_MIXED_INTEGER_PROGRAMMING:
      return false;
#endif
'''))

additions.append(Addition(
    Path.cwd()/'ortools'/'linear_solver'/'linear_solver.cc',
    '''        {MPSolver::XPRESS_MIXED_INTEGER_PROGRAMMING, "xpress"},
''',
    '''        {MPSolver::SIRIUS_LINEAR_PROGRAMMING, "sirius_lp"},
        {MPSolver::SIRIUS_MIXED_INTEGER_PROGRAMMING, "sirius"},
'''))

additions.append(Addition(
    Path.cwd()/'ortools'/'linear_solver'/'linear_solver.h',
    '''    COPT_MIXED_INTEGER_PROGRAMMING = 104,
''',
    '''    SIRIUS_LINEAR_PROGRAMMING = 105,
    SIRIUS_MIXED_INTEGER_PROGRAMMING = 106,
'''))

additions.append(Addition(
    Path.cwd()/'ortools'/'linear_solver'/'linear_solver.h',
    '  friend class XpressInterface;\n',
    '  friend class SiriusInterface;\n'))

additions.append(Addition(
    Path.cwd()/'ortools'/'linear_solver'/'linear_solver.proto',
    'HIGHS_LINEAR_PROGRAMMING = 15;\n',
    '''    SIRIUS_LINEAR_PROGRAMMING = 110;
    SIRIUS_MIXED_INTEGER_PROGRAMMING = 111;
    '''
))

# enable xpress for mathopt-python (to remove starting v9.16)
additions.append(Addition(
    Path.cwd()/'ortools'/'math_opt'/'python'/'parameters.py',
    'SANTORINI = math_opt_parameters_pb2.SOLVER_TYPE_SANTORINI\n',
    '    XPRESS = math_opt_parameters_pb2.SOLVER_TYPE_XPRESS\n'
))

# graph max-flow test: ROOT_DIR is used to locate the test-data files. It was
# defined with ${CMAKE_SOURCE_DIR}, the TOP-LEVEL source dir, which through
# FetchContent is the or-tools-rte root (the file is not found and
# SimpleMaxFlowTest.ProblematicProblemWithMaxCapacity fails).
# ${PROJECT_SOURCE_DIR} is the ortools root, which is what the test wants.
replacements.append(Addition(
    Path.cwd()/'ortools'/'graph'/'CMakeLists.txt',
    '-DROOT_DIR="${CMAKE_SOURCE_DIR}"',
    '-DROOT_DIR="${PROJECT_SOURCE_DIR}"'))

# rcpsp python test: the test-data file was located with a path relative to the
# CWD (../../../ortools/...), which only works when the ortools source tree is
# exactly three levels above the CWD and named 'ortools'. Through FetchContent
# the tree is named 'ortools-src', so the file is not found. Anchor the path on
# the test file itself instead of the CWD.
replacements.append(Addition(
    Path.cwd()/'ortools'/'scheduling'/'python'/'rcpsp_test.py',
    '            filename = f"../../../{data}"',
    '            filename = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),\n'
    '                                    "..", "..", "..", data))'))

# check_dependencies: pkg_resources (setuptools) is not always installed (e.g.
# in the test venv) and the imported name is never used, so make the import
# optional instead of crashing the test.
replacements.append(Addition(
    Path.cwd()/'examples'/'contrib'/'check_dependencies.py',
    'from pkg_resources import parse_version\n',
    '''try:
  from pkg_resources import parse_version  # noqa: F401
except ImportError:
  # pkg_resources (setuptools) is not always installed (e.g. in the test venv)
  # and the imported name is not used.
  pass
'''))

# v9.15 introduced the bintest framework (examples/*/CMakeBazel.txt) for the
# sample tests. Some of them reference the test-data files with
# ${CMAKE_SOURCE_DIR}, which is the TOP-LEVEL source dir. When ortools is built
# through FetchContent (as this repo does), that is the or-tools-rte root, so the
# files are not found and the bzl_* sample tests fail. ${PROJECT_SOURCE_DIR} is
# the ortools root (the most recent project() call), which is what we want.
if newer_than_v9_15:
    for _cmake_bazel in (
        Path.cwd() / 'examples' / 'cpp' / 'CMakeBazel.txt',
        Path.cwd() / 'examples' / 'python' / 'CMakeBazel.txt',
    ):
        replacements.append(Addition(
            _cmake_bazel,
            '${CMAKE_SOURCE_DIR}',
            '${PROJECT_SOURCE_DIR}'))

    # The java samples/tests declare their dependency on the locally built jar
    # with an open version range (e.g. [9.15.6755,)). Maven range resolution
    # also queries Maven Central, where the next or-tools pre-release
    # (10.0.0-rc1) is published. Since it sorts higher, Maven downloads it
    # instead of using the local jar; being compiled for Java 21 it then fails
    # the sample compile (class file has wrong version 65.0, should be 55.0).
    # Pin the dependency to the exact version built in this job, as done for
    # the native artifacts in pom-full.xml.in.
    _pom_java_dep_range = (
        '    <version>[@PROJECT_VERSION_MAJOR@.@PROJECT_VERSION_MINOR@.'
        '@PROJECT_VERSION_PATCH@@JAVA_RELEASE@,)</version>')
    for _pom in (
        Path.cwd() / 'ortools' / 'java' / 'pom-sample.xml.in',
        Path.cwd() / 'ortools' / 'java' / 'pom-test.xml.in',
    ):
        replacements.append(Addition(
            _pom,
            _pom_java_dep_range,
            '    <version>@PROJECT_VERSION@@JAVA_RELEASE@</version>'))

    # math_opt xpress solver test, static builds only: the xpress_solver.cc
    # object (which carries the MATH_OPT_REGISTER_SOLVER static initializer)
    # is part of the math_opt_solvers OBJECT library, folded into the static
    # libortools. The test never references a XpressSolver symbol, so the
    # linker drops the object and the solver is never registered: every test
    # fails with "solver type SOLVER_TYPE_XPRESS is not registered".
    # Compiling xpress_solver.cc directly into the test forces the
    # registration. In shared builds the object already lives in libortools.so
    # and adding it here would run the registration twice (CHECK failure).
    # A generator expression cannot be used here: $<IF:cond,,src> is not a
    # valid genex (empty branches are dropped when parsing the commas), so
    # the source list is built at configure time instead.
    replacements.append(Addition(
        Path.cwd() / 'ortools' / 'math_opt' / 'solvers' / 'CMakeLists.txt',
        '''if(USE_XPRESS)
  ortools_cxx_test(
    NAME
      math_opt_solvers_xpress_solver_test
    SOURCES
      "xpress_solver_test.cc"
''',
        '''if(USE_XPRESS)
  # See or-tools-rte patch: in static builds the xpress_solver.cc object
  # (which carries the MATH_OPT_REGISTER_SOLVER static initializer) is dropped
  # by the linker, so the solver is never registered. Compile it into the
  # test to force the registration. In shared builds the object already lives
  # in libortools.so and adding it here would register the solver twice.
  set(_xpress_solver_test_sources "xpress_solver_test.cc")
  if(NOT BUILD_SHARED_LIBS)
    list(APPEND _xpress_solver_test_sources "xpress_solver.cc")
  endif()
  ortools_cxx_test(
    NAME
      math_opt_solvers_xpress_solver_test
    SOURCES
      ${_xpress_solver_test_sources}
'''))

# xpress_interface_test (XpressFixtureMIP.Write): Xpress >= 9.6.2 prepends
# comment lines (version and timestamp) to the MPS output, which the test
# does not expect and cannot expect (volatile content). Strip the leading
# comment lines before comparing.
replacements.append(Addition(
    Path.cwd() / 'ortools' / 'linear_solver' / 'xpress_interface_test.cc',
    '  // clang-format on\n  EXPECT_EQ(tmpBuffer.str(), expectedMps);\n',
    '''  // clang-format on
  // or-tools-rte patch: Xpress >= 9.6.2 prepends comment lines (version and
  // timestamp) to the MPS output. Strip the leading comment lines so the
  // comparison is not affected by this volatile content.
  {
    std::string actualMps = tmpBuffer.str();
    while (!actualMps.empty() && actualMps.front() == '*') {
      const size_t newline = actualMps.find('\\n');
      actualMps = (newline == std::string::npos) ? "" : actualMps.substr(newline + 1);
    }
    EXPECT_EQ(actualMps, expectedMps);
  }
'''))

# run patch
for a in additions:
    add_in_file(a.filepath, a.search, a.search+a.add)
for a in replacements:
    replace_in_file(a.filepath, a.search, a.add)
