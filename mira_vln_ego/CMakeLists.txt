cmake_minimum_required(VERSION 3.8)
project(mira_vln_ego)
find_package(ament_cmake REQUIRED)
find_package(Eigen3 REQUIRED)
set(deps rclcpp geometry_msgs message_filters nav_msgs sensor_msgs std_msgs tf2 tf2_ros quadrotor_msgs)
foreach(dep IN LISTS deps)
  find_package(${dep} REQUIRED)
endforeach()
add_executable(lidar_planner
  src/lidar_planner.cpp src/grid_map.cpp
  vendor/bspline_opt/src/bspline_optimizer.cpp vendor/bspline_opt/src/uniform_bspline.cpp
  vendor/path_searching/src/dyn_a_star.cpp vendor/traj_utils/src/polynomial_traj.cpp)
target_compile_features(lidar_planner PRIVATE cxx_std_17)
target_compile_options(lidar_planner PRIVATE -O2)
target_include_directories(lidar_planner PRIVATE include vendor/bspline_opt/include
  vendor/path_searching/include vendor/traj_utils/include)
target_link_libraries(lidar_planner Eigen3::Eigen)
ament_target_dependencies(lidar_planner ${deps})
install(TARGETS lidar_planner DESTINATION lib/${PROJECT_NAME})
install(FILES LICENSE UPSTREAM.txt DESTINATION share/${PROJECT_NAME})
ament_package()
