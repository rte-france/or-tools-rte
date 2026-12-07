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
    # or-tools-rte patch: same as in ortools_cxx_test above. In static builds the
    # linker drops sirius_interface.o from the libortools archive (the test only
    # reaches the solver through the string-based factory lookup), so the
    # factory registration never happens. Link the object library to force it in.
    if(NOT BUILD_SHARED_LIBS)
      target_link_libraries(test_sirius_interface PRIVATE
        $<TARGET_OBJECTS:${PROJECT_NAME}_linear_solver>
        $<TARGET_OBJECTS:${PROJECT_NAME}_math_opt_solvers>)
    endif()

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

    # The cgc sample library is declared TYPE SHARED even in static builds.
    # Its shared library then embeds its own copy of the or-tools objects it
    # uses (constraint_solver.cc among them) while the sample executable
    # links the static libortools separately: the same translation unit ends
    # up both in libbzl_cc_example_cgc.so and in the executable, and the
    # absl static flags it defines (cp_trace_propagation) are registered
    # twice, aborting the bintest with "Something is wrong with flag".
    # Dropping TYPE SHARED makes the sample library follow BUILD_SHARED_LIBS.
    replacements.append(Addition(
        Path.cwd() / 'examples' / 'cpp' / 'CMakeBazel.txt',
        '''ortools_cxx_library(
  NAME bzl_cc_example_cgc
  SOURCES
    cgc.cc
    cgc.h
    cgc_data.h
  TYPE SHARED
)''',
        '''ortools_cxx_library(
  NAME bzl_cc_example_cgc
  SOURCES
    cgc.cc
    cgc.h
    cgc_data.h
)'''))

# Static builds: the objects that register the solver factories
# (linear_solver/*_interface.cc, math_opt/solvers/*_solver.cc) live in
# OBJECT libraries folded into the static libortools. A test binary that
# does not reference a given factory symbol makes the linker drop that
# object, so the static initializers calling
# MPSolverInterfaceFactoryRepository::Register() / the math_opt solver
# registration never run and the test aborts with "No factory registered
# for problem type ...". Linking the object libraries into every test
# forces the registration. In shared builds the objects already live in
# libortools.so, where they are loaded unconditionally.
if newer_than_v9_15:
    _test_link = '''  target_link_libraries(${TEST_NAME} PRIVATE
    ${PROJECT_NAMESPACE}::ortools
    ${PROJECT_NAMESPACE}::base_gmock
    ${TEST_LINK_LIBRARIES}
  )'''
else:
    _test_link = '''  target_link_libraries(${TEST_NAME} PRIVATE
    ${PROJECT_NAMESPACE}::ortools
    ${TEST_LINK_LIBRARIES}
  )'''
replacements.append(Addition(
    Path.cwd()/'cmake'/'cpp.cmake',
    _test_link,
    _test_link + '''
  # or-tools-rte patch: in static builds the objects that register the
  # solver factories are dropped by the linker when the test does not
  # reference them, so the factories are never registered. Link the object
  # libraries to force the registration (see the patch notes).
  if(NOT BUILD_SHARED_LIBS)
    target_link_libraries(${TEST_NAME} PRIVATE
      $<TARGET_OBJECTS:${PROJECT_NAME}_linear_solver>
      $<TARGET_OBJECTS:${PROJECT_NAME}_math_opt_solvers>)
  endif()'''))

# Same fix for the sample/bintest executables, which abort the same way
# when a bintest drives a solver that was never registered (strawberry
# column generation uses GLOP, linear_solver_protocol_buffers uses SCIP).
# The ortools_cxx_binary() function only exists since v9.15.
if newer_than_v9_15:
    replacements.append(Addition(
        Path.cwd()/'cmake'/'cpp.cmake',
        '  target_link_libraries(${BINARY_NAME} PRIVATE ${PROJECT_NAMESPACE}::ortools ${BINARY_LINK_LIBRARIES})',
        '''  target_link_libraries(${BINARY_NAME} PRIVATE ${PROJECT_NAMESPACE}::ortools ${BINARY_LINK_LIBRARIES})
  # or-tools-rte patch: same as in ortools_cxx_test above.
  if(NOT BUILD_SHARED_LIBS)
    target_link_libraries(${BINARY_NAME} PRIVATE
      $<TARGET_OBJECTS:${PROJECT_NAME}_linear_solver>
      $<TARGET_OBJECTS:${PROJECT_NAME}_math_opt_solvers>)
  endif()'''))

# The vector_bin_packing sample main is a legacy raw add_executable (it
# predates ortools_cxx_binary), so it also misses the factory registrations
# in static builds. It is the only legacy main registered as a ctest
# (cxx_packing_vector_bin_packing) and aborts with "No factory registered
# for problem type sat". Same fix as above; the line is identical in
# v9.13..v9.15 so no version guard is needed.
replacements.append(Addition(
    Path.cwd()/'ortools'/'packing'/'CMakeLists.txt',
    'target_link_libraries(vector_bin_packing PRIVATE ${PROJECT_NAMESPACE}::ortools)',
    '''target_link_libraries(vector_bin_packing PRIVATE ${PROJECT_NAMESPACE}::ortools)
# or-tools-rte patch: same as in ortools_cxx_binary above.
if(NOT BUILD_SHARED_LIBS)
  target_link_libraries(vector_bin_packing PRIVATE
    $<TARGET_OBJECTS:${PROJECT_NAME}_linear_solver>
    $<TARGET_OBJECTS:${PROJECT_NAME}_math_opt_solvers>)
endif()'''))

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

# math_opt MIP solution-hint tests: replace regex-based log matching with
# ordered literal substrings. The Windows dump showed the access violation in
# re2.dll while matching the captured Xpress log.
# The shared test was added in v9.15.
if newer_than_v9_15:
    replacements.append(Addition(
        Path.cwd() / 'ortools' / 'math_opt' / 'solver_tests' / 'ip_model_solve_parameters_tests.h',
        '#include <string>\n',
        '#include <string>\n#include <vector>\n'))
    replacements.append(Addition(
        Path.cwd() / 'ortools' / 'math_opt' / 'solver_tests' / 'ip_model_solve_parameters_tests.h',
        '''                         std::optional<SolveParameters> two_hint_params,
                         std::string hint_accepted_message_regex)
      : solver_type(solver_type),
        single_hint_params(single_hint_params),
        two_hint_params(two_hint_params),
        hint_accepted_message_regex(hint_accepted_message_regex) {}
''',
        '''                         std::optional<SolveParameters> two_hint_params,
                         std::vector<std::string> hint_accepted_message_parts)
      : solver_type(solver_type),
        single_hint_params(single_hint_params),
        two_hint_params(two_hint_params),
        hint_accepted_message_parts(hint_accepted_message_parts) {}
'''))
    replacements.append(Addition(
        Path.cwd() / 'ortools' / 'math_opt' / 'solver_tests' / 'ip_model_solve_parameters_tests.h',
        '''  // A testing::ContainsRegex-compatible regex for the expected hint-acceptance
  // message. see http://go/gunitadvanced#regular-expression-syntax)
  std::string hint_accepted_message_regex;
''',
        '''  // Ordered substrings expected in the hint-acceptance message on a single
  // line. The test uses simple string matching rather than regex matching.
  std::vector<std::string> hint_accepted_message_parts;
'''))
    replacements.append(Addition(
        Path.cwd() / 'ortools' / 'math_opt' / 'solver_tests' / 'ip_model_solve_parameters_tests.h',
        '''  const std::string& HintAcceptedMessageRegex() const {
    return GetParam().hint_accepted_message_regex;
  }
''',
        '''  const std::vector<std::string>& HintAcceptedMessageParts() const {
    return GetParam().hint_accepted_message_parts;
  }
'''))
    replacements.append(Addition(
        Path.cwd() / 'ortools' / 'math_opt' / 'solver_tests' / 'ip_model_solve_parameters_tests.cc',
        '''std::string PrintParams(const std::optional<SolveParameters>& params) {
  return params.has_value() ? ProtobufShortDebugString(params->Proto())
                            : "nullopt";
}

}  // namespace
''',
        '''std::string PrintParams(const std::optional<SolveParameters>& params) {
  return params.has_value() ? ProtobufShortDebugString(params->Proto())
                            : "nullopt";
}

bool ContainsSubstringsInOrderOnSameLine(
    const std::string& text, const std::vector<std::string>& parts) {
  for (std::size_t line_begin = 0; line_begin <= text.size();) {
    std::size_t line_end = text.find('\\n', line_begin);
    if (line_end == std::string::npos) line_end = text.size();

    std::size_t search_from = line_begin;
    bool found_all_parts = true;
    for (const std::string& part : parts) {
      const std::size_t position = text.find(part, search_from);
      if (position == std::string::npos || position + part.size() > line_end) {
        found_all_parts = false;
        break;
      }
      search_from = position + part.size();
    }
    if (found_all_parts) return true;
    if (line_end == text.size()) break;
    line_begin = line_end + 1;
  }
  return false;
}

}  // namespace
'''))
    replacements.append(Addition(
        Path.cwd() / 'ortools' / 'math_opt' / 'solver_tests' / 'ip_model_solve_parameters_tests.cc',
        '''  out << "{ solver_type: " << params.solver_type
      << " single_hint_params: " << PrintParams(params.single_hint_params)
      << " two_hint_params: " << PrintParams(params.two_hint_params)
      << ", hint_message_regex: " << params.hint_accepted_message_regex << " }";
  return out;
''',
        '''  out << "{ solver_type: " << params.solver_type
      << " single_hint_params: " << PrintParams(params.single_hint_params)
      << " two_hint_params: " << PrintParams(params.two_hint_params)
      << ", hint_message_parts: [";
  for (std::size_t i = 0; i < params.hint_accepted_message_parts.size(); ++i) {
    if (i > 0) out << ", ";
    out << '"' << params.hint_accepted_message_parts[i] << '"';
  }
  out << "] }";
  return out;
'''))
    replacements.append(Addition(
        Path.cwd() / 'ortools' / 'math_opt' / 'solver_tests' / 'ip_model_solve_parameters_tests.cc',
        '  EXPECT_THAT(log.str(), testing::ContainsRegex(HintAcceptedMessageRegex()));',
        '''  const std::string log_output = log.str();
  EXPECT_TRUE(ContainsSubstringsInOrderOnSameLine(log_output,
                                                  HintAcceptedMessageParts()))
      << "Log output:\\n"
      << log_output;'''))
    replacements.append(Addition(
        Path.cwd() / 'ortools' / 'math_opt' / 'solvers' / 'xpress_solver_test.cc',
        '"User solution (.*) stored"',
        '{"User solution ", " stored"}'))
    replacements.append(Addition(
        Path.cwd() / 'ortools' / 'math_opt' / 'solvers' / 'gscip_solver_test.cc',
        '''  std::string hint_message_regex =
      "feasible solution found by completesol heuristic";

  return SolutionHintTestParams(SolverType::kGscip, single_hint_params,
                                two_hint_params, hint_message_regex);
''',
        '''  std::vector<std::string> hint_message_parts = {
      "feasible solution found by completesol heuristic"};

  return SolutionHintTestParams(SolverType::kGscip, single_hint_params,
                                two_hint_params, hint_message_parts);
'''))
    replacements.append(Addition(
        Path.cwd() / 'ortools' / 'math_opt' / 'solvers' / 'highs_solver_test.cc',
        '''  std::string hint_message_regex =
      "Attempting to find feasible solution by "
      "solving MIP for user-supplied values of";
  return SolutionHintTestParams(SolverType::kHighs, solve_params, std::nullopt,
                                hint_message_regex);
''',
        '''  std::vector<std::string> hint_message_parts = {
      "Attempting to find feasible solution by "
      "solving MIP for user-supplied values of"};
  return SolutionHintTestParams(SolverType::kHighs, solve_params, std::nullopt,
                                hint_message_parts);
'''))
    replacements.append(Addition(
        Path.cwd() / 'ortools' / 'math_opt' / 'solvers' / 'cp_sat_solver_test.cc',
        '''  // Matches "best:", "next:" and "hint" appearing in the same line
  std::string hint_message_regex = "best:.*next:.*hint";
  return SolutionHintTestParams(SolverType::kCpSat, solve_params, std::nullopt,
                                hint_message_regex);
''',
        '''  // Matches "best:", "next:" and "hint" appearing in the same line.
  const std::vector<std::string> hint_message_parts = {
      "best:", "next:", "hint"};
  return SolutionHintTestParams(SolverType::kCpSat, solve_params, std::nullopt,
                                hint_message_parts);
'''))

# math_opt elemental python bindings: MSVC fails to resolve the type aliases
# (AttrType, ValueType, Key) declared in the body of the attribute
# registration ForEach callback's generic lambda when they are used as
# template arguments inside the nested lambdas (error C2923: 'Key' is not a
# valid template type argument). Backport of google/or-tools commit
# 789b146409 ("math_opt: fix python elemental build on windows"): the
# registration logic is moved to a dedicated function template, where the
# aliases are at function template scope and MSVC resolves them correctly.
if newer_than_v9_15:
    _elemental_cc = Path.cwd() / 'ortools' / 'math_opt' / 'elemental' / 'python' / 'elemental.cc'
    replacements.append(Addition(
        _elemental_cc,
        '''  // Export attribute operations.
  ForEach(
      // NOLINTNEXTLINE(clang-diagnostic-pre-c++20-compat)
      [&elemental]<typename Descriptor>(const Descriptor&) {
        using AttrType = typename Descriptor::AttrType;
        using ValueType = typename Descriptor::ValueType;
        using Key = AttrKeyFor<AttrType>;

        elemental.def("clear_attr", &Elemental::AttrClear<AttrType>,
                      arg("attr"));

        // Get:
        elemental.def(
            "get_attr",
            [](const Elemental& e, AttrType attr, const Key& key) {
              return ThrowIfError(
                  e.GetAttr<Elemental::StatusPolicy>(attr, key));
            },
            arg("attr"), arg("key"));
        elemental.def(
            "get_attrs",
            [](const Elemental& e, const AttrType a,
               py::array_t<int64_t> keys) {
              return MapToArray<ValueType>(
                  AttrKeyArrayView<Key>(keys), [&](Key key) {
                    return ThrowIfError(
                        e.GetAttr<Elemental::StatusPolicy>(a, key));
                  });
            },
            arg("attr"), arg("keys"));

        // Set:
        elemental.def(
            "set_attr",
            [](Elemental& e, AttrType attr, const Key& key,
               const ValueTypeFor<AttrType> value) {
              return ThrowIfError(
                  e.SetAttr<Elemental::StatusPolicy>(attr, key, value));
            },
            arg("attr"), arg("key"), arg("value"));
        elemental.def(
            "set_attrs",
            [](Elemental& e, AttrType attr, const py::array_t<int64_t>& keys,
               const py::array_t<ValueType>& values) {
              const AttrKeyArrayView<Key> keys_view(keys);
              // We need to check for duplicates and existence first, as we
              // don't want to end up with a partially mutated state on error.
              ThrowIfError(CheckForDuplicates(keys_view));
              ThrowIfError(CheckForElementExistence(e, attr, keys_view));
              const auto values_view = values.template unchecked<1>();
              const int64_t num_elements = keys_view.size();
              for (int i = 0; i < num_elements; ++i) {
                e.SetAttr<Elemental::UBPolicy>(attr, keys_view[i],
                                               values_view[i]);
              }
            },
            arg("attr"), arg("key"), arg("value"));

        // IsNonDefault:
        elemental.def(
            "is_attr_non_default",
            [](const Elemental& e, AttrType attr, const Key& key) {
              return ThrowIfError(
                  e.AttrIsNonDefault<Elemental::StatusPolicy>(attr, key));
            },
            arg("attr"), arg("key"));
        elemental.def(
            "bulk_is_attr_non_default",
            [](const Elemental& e, AttrType attr,
               const py::array_t<int64_t>& keys) {
              return MapToArray<bool>(
                  AttrKeyArrayView<Key>(keys), [&](Key key) {
                    return ThrowIfError(
                        e.AttrIsNonDefault<Elemental::StatusPolicy>(attr, key));
                  });
            },
            arg("attr"), arg("key"));
        if constexpr (GetAttrKeySize<AttrType>() >= 1) {
          elemental.def("slice_attr", &slice_attr<AttrType>);
          elemental.def("get_attr_slice_size", &get_attr_slice_size<AttrType>);
        }

        // NumNonDefaults:
        elemental.def("get_attr_num_non_defaults",
                      &Elemental::AttrNumNonDefaults<AttrType>, arg("attr"));

        // GetNonDefaults:
        elemental.def(
            "get_attr_non_defaults",
            [](const Elemental& e, AttrType attr) {
              const std::vector<AttrKeyFor<AttrType>> non_defaults =
                  e.AttrNonDefaults(attr);
              return ConvertAttrKeysToNpArray(
                  absl::MakeConstSpan(non_defaults));
            },
            arg("attr"));
      },
      AllAttrTypeDescriptors{});''',
        '''
  // Export attribute operations.
  ForEach(
      [&elemental]<typename Descriptor>(const Descriptor&) {
        RegisterAttrOperations<Descriptor>(elemental);
      },
      AllAttrTypeDescriptors{});'''))
    additions.append(Addition(
        _elemental_cc,
        '  return ThrowIfError(DynamicGetSliceSize(e, attr, key_index, element_id));\n}',
        '''

template <typename Descriptor>
void RegisterAttrOperations(
    py::class_<Elemental, std::unique_ptr<Elemental>>& elemental) {
  using AttrType = typename Descriptor::AttrType;
  using ValueType = typename Descriptor::ValueType;
  using Key = AttrKeyFor<AttrType>;

  elemental.def("clear_attr", &Elemental::AttrClear<AttrType>,
                arg("attr"));

  // Get:
  elemental.def(
      "get_attr",
      [](const Elemental& e, AttrType attr, const Key& key) {
        return ThrowIfError(
            e.GetAttr<Elemental::StatusPolicy>(attr, key));
      },
      arg("attr"), arg("key"));
  elemental.def(
      "get_attrs",
      [](const Elemental& e, const AttrType a,
         py::array_t<int64_t> keys) {
        return MapToArray<ValueType>(
            AttrKeyArrayView<Key>(keys), [&](Key key) {
              return ThrowIfError(
                  e.GetAttr<Elemental::StatusPolicy>(a, key));
            });
      },
      arg("attr"), arg("keys"));

  // Set:
  elemental.def(
      "set_attr",
      [](Elemental& e, AttrType attr, const Key& key,
         const ValueTypeFor<AttrType> value) {
        return ThrowIfError(
            e.SetAttr<Elemental::StatusPolicy>(attr, key, value));
      },
      arg("attr"), arg("key"), arg("value"));
  elemental.def(
      "set_attrs",
      [](Elemental& e, AttrType attr, const py::array_t<int64_t>& keys,
         const py::array_t<ValueType>& values) {
        const AttrKeyArrayView<Key> keys_view(keys);
        // We need to check for duplicates and existence first, as we
        // don't want to end up with a partially mutated state on error.
        ThrowIfError(CheckForDuplicates(keys_view));
        ThrowIfError(CheckForElementExistence(e, attr, keys_view));
        const auto values_view = values.template unchecked<1>();
        const int64_t num_elements = keys_view.size();
        for (int i = 0; i < num_elements; ++i) {
          e.SetAttr<Elemental::UBPolicy>(attr, keys_view[i],
                                         values_view[i]);
        }
      },
      arg("attr"), arg("key"), arg("value"));

  // IsNonDefault:
  elemental.def(
      "is_attr_non_default",
      [](const Elemental& e, AttrType attr, const Key& key) {
        return ThrowIfError(
            e.AttrIsNonDefault<Elemental::StatusPolicy>(attr, key));
      },
      arg("attr"), arg("key"));
  elemental.def(
      "bulk_is_attr_non_default",
      [](const Elemental& e, AttrType attr,
         const py::array_t<int64_t>& keys) {
        return MapToArray<bool>(
            AttrKeyArrayView<Key>(keys), [&](Key key) {
              return ThrowIfError(
                  e.AttrIsNonDefault<Elemental::StatusPolicy>(attr, key));
            });
      },
      arg("attr"), arg("key"));
  if constexpr (GetAttrKeySize<AttrType>() >= 1) {
    elemental.def("slice_attr", &slice_attr<AttrType>);
    elemental.def("get_attr_slice_size", &get_attr_slice_size<AttrType>);
  }

  // NumNonDefaults:
  elemental.def("get_attr_num_non_defaults",
                &Elemental::AttrNumNonDefaults<AttrType>, arg("attr"));

  // GetNonDefaults:
  elemental.def(
      "get_attr_non_defaults",
      [](const Elemental& e, AttrType attr) {
        const std::vector<AttrKeyFor<AttrType>> non_defaults =
            e.AttrNonDefaults(attr);
        return ConvertAttrKeysToNpArray(
            absl::MakeConstSpan(non_defaults));
      },
      arg("attr"));
}
'''))


# The venv (and on non-UNIX, the python install) consumes the locally built wheel
# through `pip install --find-links=...`. Without --no-index, modern pip resolves
# the same version against the package index first: since 9.15.6755 is the
# official or-tools version published on PyPI, the venv ends up with Google's
# PyPI wheel instead of our build (which misses modules added after the release
# cut, e.g. ortools.util.python.pybind_solve_interrupter_testing). Plain
# --no-index breaks the dependency resolution (absl-py, numpy, pandas... are
# only on the index), so the wheel is installed in two steps: first the local
# wheel as-is (--no-index --no-deps), then a second call where ortools is
# already satisfied and only its dependencies are resolved from the index.
if newer_than_v9_15:
    replacements.append(Addition(
        Path.cwd()/'cmake'/'python.cmake',
        '''    COMMAND ${VENV_Python3_EXECUTABLE} -m pip install
      --find-links=${CMAKE_CURRENT_BINARY_DIR}/python/dist ${PYTHON_PROJECT}==${PROJECT_VERSION}${PYTHON_RELEASE}''',
        '''    # --no-index --no-deps: force the locally built wheel (see above), the
    # second call resolves its dependencies from the index.
    COMMAND ${VENV_Python3_EXECUTABLE} -m pip install
      --no-index --no-deps
      --find-links=${CMAKE_CURRENT_BINARY_DIR}/python/dist ${PYTHON_PROJECT}==${PROJECT_VERSION}${PYTHON_RELEASE}
    COMMAND ${VENV_Python3_EXECUTABLE} -m pip install
      --find-links=${CMAKE_CURRENT_BINARY_DIR}/python/dist ${PYTHON_PROJECT}==${PROJECT_VERSION}${PYTHON_RELEASE}'''))
    replacements.append(Addition(
        Path.cwd()/'cmake'/'python-install.cmake.in',
        '''    COMMAND @Python3_EXECUTABLE@ -m pip install
    --find-links=dist @PYTHON_PROJECT@==@PROJECT_VERSION@@PYTHON_RELEASE@
  )''',
        '''    # --no-index --no-deps first (same rationale as cmake/python.cmake):
    # force the locally built wheel, the second call resolves the
    # dependencies from the index with ortools already satisfied.
    COMMAND @Python3_EXECUTABLE@ -m pip install
    --no-index --no-deps
    --find-links=dist @PYTHON_PROJECT@==@PROJECT_VERSION@@PYTHON_RELEASE@
  )
  execute_process(
    WORKING_DIRECTORY @PROJECT_BINARY_DIR@/python
    COMMAND @Python3_EXECUTABLE@ -m pip install
    --find-links=dist @PYTHON_PROJECT@==@PROJECT_VERSION@@PYTHON_RELEASE@
  )'''))

# run patch
for a in additions:
    add_in_file(a.filepath, a.search, a.search+a.add)
for a in replacements:
    replace_in_file(a.filepath, a.search, a.add)
