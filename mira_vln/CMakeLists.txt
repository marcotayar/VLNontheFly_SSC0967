cmake_minimum_required(VERSION 3.18)
project(mira_vln LANGUAGES CXX)

find_package(ament_cmake REQUIRED)
option(MIRA_VLN_BUILD_INFERENCE "Build Jetson TensorRT Edge-LLM region inference" OFF)
if(MIRA_VLN_BUILD_INFERENCE)
enable_language(CUDA)
find_package(OpenCV REQUIRED COMPONENTS core imgproc)
find_package(nlohmann_json REQUIRED)
find_package(CUDAToolkit REQUIRED)
find_package(cv_bridge REQUIRED)
find_package(rclcpp REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(std_msgs REQUIRED)

set(EDGELLM_SOURCE_DIR "" CACHE PATH "TensorRT Edge-LLM source tree")
set(EDGELLM_BUILD_DIR "" CACHE PATH "TensorRT Edge-LLM build tree")
set(TRT_PACKAGE_DIR "" CACHE PATH "TensorRT installation prefix")
if(NOT EDGELLM_SOURCE_DIR OR NOT EDGELLM_BUILD_DIR OR NOT TRT_PACKAGE_DIR)
  message(FATAL_ERROR "Set EDGELLM_SOURCE_DIR, EDGELLM_BUILD_DIR and TRT_PACKAGE_DIR for the Jetson Orin runtime")
endif()
find_library(NVINFER_LIBRARY nvinfer HINTS ${TRT_PACKAGE_DIR}/lib REQUIRED)
find_library(NVONNXPARSER_LIBRARY nvonnxparser HINTS ${TRT_PACKAGE_DIR}/lib REQUIRED)
find_library(CUDA_DEVRT_LIBRARY cudadevrt HINTS ${CUDAToolkit_LIBRARY_DIR} REQUIRED)

add_executable(region_inference src/region_inference.cpp src/device_link.cu)
set_target_properties(region_inference PROPERTIES CUDA_ARCHITECTURES 87 CUDA_SEPARABLE_COMPILATION ON CUDA_RESOLVE_DEVICE_SYMBOLS ON)
target_compile_features(region_inference PRIVATE cxx_std_17)
target_include_directories(region_inference PRIVATE
  ${EDGELLM_SOURCE_DIR}/cpp ${EDGELLM_SOURCE_DIR}/examples/multimodal
  ${EDGELLM_SOURCE_DIR}/3rdParty/nlohmannJson/include ${EDGELLM_SOURCE_DIR}/3rdParty/stb
  ${TRT_PACKAGE_DIR}/include)
target_link_options(region_inference PRIVATE
  "$<HOST_LINK:LINKER:--wrap=_cudaLaunchKernelEx>"
  "$<HOST_LINK:LINKER:--unresolved-symbols=ignore-in-shared-libs>")
ament_target_dependencies(region_inference cv_bridge rclcpp sensor_msgs std_msgs)
target_link_libraries(region_inference
  ${OpenCV_LIBS} nlohmann_json::nlohmann_json
  ${EDGELLM_BUILD_DIR}/cpp/libedgellmCore.a
  ${EDGELLM_SOURCE_DIR}/cpp/kernels/cuteDSLArtifact/aarch64/sm_87/libcutedsl_aarch64.a
  ${EDGELLM_BUILD_DIR}/cpp/libtrt_edgellm_cutedsl_cudart_shim.a
  CUDA::cuda_driver ${NVONNXPARSER_LIBRARY} ${NVINFER_LIBRARY} CUDA::cudart
  ${CUDA_DEVRT_LIBRARY} CUDA::cudart_static rt pthread dl)

install(TARGETS region_inference DESTINATION lib/${PROJECT_NAME})
endif()
install(PROGRAMS scripts/region_gate.py DESTINATION lib/${PROJECT_NAME})
install(FILES scripts/projection.py DESTINATION lib/${PROJECT_NAME})
install(FILES LICENSE DESTINATION share/${PROJECT_NAME})
install(DIRECTORY config launch DESTINATION share/${PROJECT_NAME})
if(BUILD_TESTING)
  find_package(Python3 REQUIRED COMPONENTS Interpreter)
  enable_testing()
  add_test(NAME lidar_projection COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/test/test_projection.py)
  set_tests_properties(lidar_projection PROPERTIES ENVIRONMENT "PYTHONPATH=${CMAKE_CURRENT_SOURCE_DIR}/scripts")
endif()
ament_package()
