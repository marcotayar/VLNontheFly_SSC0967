#include <bspline_opt/bspline_optimizer.h>
#include <geometry_msgs/msg/pose_stamped.hpp>
#include <message_filters/subscriber.h>
#include <message_filters/sync_policies/approximate_time.h>
#include <message_filters/synchronizer.h>
#include <nav_msgs/msg/odometry.hpp>
#include <nav_msgs/msg/path.hpp>
#include <quadrotor_msgs/msg/position_command.hpp>
#include <sensor_msgs/msg/point_cloud2.hpp>
#include <std_msgs/msg/string.hpp>
#include <tf2_ros/buffer.h>
#include <tf2_ros/transform_listener.h>
#include <array>
#include <chrono>
#include <cstring>
#include <cstdlib>

using Vec = Eigen::Vector3d;
using Cloud = sensor_msgs::msg::PointCloud2;
using Odom = nav_msgs::msg::Odometry;
using Goal = geometry_msgs::msg::PoseStamped;
using Command = quadrotor_msgs::msg::PositionCommand;
using Policy = message_filters::sync_policies::ApproximateTime<Cloud, Odom>;
using Spline = ego_planner::UniformBspline;
using Steady = std::chrono::steady_clock;

template<class T> Vec xyz(const T &v) { return {v.x, v.y, v.z}; }
template<class T> void assign(T &v, const Vec &p) { v.x = p.x(); v.y = p.y(); v.z = p.z(); }
Eigen::Quaterniond quat(const geometry_msgs::msg::Quaternion &q) { return {q.w, q.x, q.y, q.z}; }

class Planner {
  rclcpp::Node::SharedPtr node_;
  tf2_ros::Buffer tf_;
  tf2_ros::TransformListener listener_;
  message_filters::Subscriber<Cloud> clouds_;
  message_filters::Subscriber<Odom> odometry_;
  message_filters::Synchronizer<Policy> sync_;
  rclcpp::Subscription<Goal>::SharedPtr goals_;
  rclcpp::Publisher<Command>::SharedPtr commands_;
  rclcpp::Publisher<nav_msgs::msg::Path>::SharedPtr debug_paths_;
  rclcpp::Publisher<std_msgs::msg::String>::SharedPtr statuses_;
  rclcpp::TimerBase::SharedPtr timer_;
  GridMap::Ptr map_;
  ego_planner::BsplineOptimizer optimizer_;
  ego_planner::SwarmTrajData other_vehicles_;
  Eigen::Isometry3d mount_ = Eigen::Isometry3d::Identity();
  Vec position_, velocity_, goal_;
  Spline pos_, vel_, acc_;
  bool have_mount_ = false, have_scan_ = false, active_ = false, map_updated_ = false;
  rclcpp::Time scan_stamp_{0, 0, RCL_ROS_TIME}, odom_stamp_{0, 0, RCL_ROS_TIME}, start_{0, 0, RCL_ROS_TIME};
  Steady::time_point received_;
  double blind_, ray_limit_, sensor_limit_, sin_min_, sin_max_, timeout_, max_goal_, tolerance_;
  double speed_, acceleration_, settle_, tracking_error_, yaw_ = 0, command_yaw_ = 0, duration_ = 0;
  uint32_t number_ = 0;

  void status(const std::string &s) {
    std_msgs::msg::String msg;
    msg.data = s;
    statuses_->publish(msg);
    RCLCPP_INFO(node_->get_logger(), "%s", s.c_str());
  }
  bool recent(const rclcpp::Time &stamp) const {
    const double age = (node_->now() - stamp).seconds();
    return stamp.nanoseconds() > 0 && age >= 0 && age <= timeout_;
  }
  bool fresh() const {
    return have_scan_ && recent(scan_stamp_) && recent(odom_stamp_) &&
      std::chrono::duration<double>(Steady::now() - received_).count() <= timeout_;
  }
  void scan(const Cloud::ConstSharedPtr &cloud, const Odom::ConstSharedPtr &odom) {
    const rclcpp::Time stamp(cloud->header.stamp), pose_stamp(odom->header.stamp);
    if (cloud->header.frame_id != "odom" || odom->header.frame_id != "odom" ||
        odom->child_frame_id != "base_link" || !recent(stamp) || !recent(pose_stamp) ||
        (have_scan_ && (stamp <= scan_stamp_ || pose_stamp <= odom_stamp_))) return;
    if (!have_mount_) {
      if (!tf_.canTransform("base_link", "lidar_link", tf2::TimePointZero)) return;
      const auto t = tf_.lookupTransform("base_link", "lidar_link", tf2::TimePointZero).transform;
      const auto q = quat(t.rotation);
      if (!xyz(t.translation).allFinite() || std::abs(q.squaredNorm() - 1) > 0.01 || !q.coeffs().allFinite()) return;
      mount_.linear() = q.normalized().toRotationMatrix();
      mount_.translation() = xyz(t.translation);
      have_mount_ = true;
    }
    const Vec body = xyz(odom->pose.pose.position), v = xyz(odom->twist.twist.linear);
    const auto q = quat(odom->pose.pose.orientation);
    if (!body.allFinite() || !v.allFinite() || !q.coeffs().allFinite() || std::abs(q.squaredNorm() - 1) > 0.01) return;
    const Eigen::Matrix3d world_R_body = q.normalized().toRotationMatrix();
    const Vec origin = body + world_R_body * mount_.translation();
    const Vec sensor_up = world_R_body * mount_.linear().col(2);
    if (!cloud->width || !cloud->height || cloud->is_bigendian ||
        uint64_t(cloud->row_step) < uint64_t(cloud->point_step) * cloud->width ||
        uint64_t(cloud->row_step) * cloud->height > cloud->data.size()) return;
    std::array<int, 3> offsets{-1, -1, -1};
    for (const auto &f : cloud->fields) {
      if (f.datatype != sensor_msgs::msg::PointField::FLOAT32 || f.count != 1 ||
          uint64_t(f.offset) + sizeof(float) > cloud->point_step) continue;
      if (f.name == "x") offsets[0] = f.offset;
      if (f.name == "y") offsets[1] = f.offset;
      if (f.name == "z") offsets[2] = f.offset;
    }
    if (*std::min_element(offsets.begin(), offsets.end()) < 0) return;
    bool fused = false;
    for (uint32_t y = 0; y < cloud->height; ++y) {
      const uint8_t *p = cloud->data.data() + size_t(y) * cloud->row_step;
      for (uint32_t x = 0; x < cloud->width; ++x, p += cloud->point_step) {
        Vec end;
        for (size_t j = 0; j < 3; ++j) { float f; std::memcpy(&f, p + offsets[j], sizeof f); end[j] = f; }
        const Vec d = end - origin;
        const double range = d.norm();
        if (!(range >= blind_ && range <= sensor_limit_)) continue;
        const double vertical = sensor_up.dot(d);
        if (vertical < sin_min_ * range || vertical > sin_max_ * range) continue;
        if (!fused && !map_->beginScan(origin, static_cast<uint32_t>(stamp.nanoseconds() / 1000000))) return;
        fused = true;
        if (range > ray_limit_) map_->ray(origin, origin + d * (ray_limit_ / range), false);
        else map_->ray(origin, end, true);
      }
    }
    if (!fused) return;
    map_->finishScan(body);
    position_ = body;
    velocity_ = world_R_body * v;
    yaw_ = std::atan2(world_R_body(1, 0), world_R_body(0, 0));
    scan_stamp_ = stamp;
    odom_stamp_ = pose_stamp;
    received_ = Steady::now();
    have_scan_ = map_updated_ = true;
  }

  bool routeClear(double from) {
    const double step = std::min(0.10, map_->getResolution() / (3 * speed_));
    for (double t = from; t < duration_; t += step)
      if (map_->getInflateOccupancy(pos_.evaluateDeBoorT(t))) return false;
    return !map_->getInflateOccupancy(goal_);
  }
  bool plan() {
    if (map_->getInflateOccupancy(position_) || map_->getInflateOccupancy(goal_)) return false;
    const double d = (goal_ - position_).norm();
    if (d <= 1e-4 || velocity_.norm() > 1.5 * speed_) return false;
    const double time = std::max({1.0, 2.0 * d / speed_, std::sqrt(6.0 * d / acceleration_)});
    auto seed = PolynomialTraj::one_segment_traj_gen(position_, velocity_, Vec::Zero(), goal_, Vec::Zero(), Vec::Zero(), time);
    const int intervals = std::max(8, static_cast<int>(std::ceil(d / 0.18)));
    double dt = time / intervals;
    std::vector<Vec> samples;
    samples.reserve(intervals + 1);
    for (int i = 0; i <= intervals; ++i) samples.push_back(seed.evaluate(i * dt));
    Eigen::MatrixXd ctrl;
    Spline::parameterizeToBspline(dt, samples, {velocity_, Vec::Zero(), Vec::Zero(), Vec::Zero()}, ctrl);
    ctrl.col(0) = position_ - dt * velocity_;
    ctrl.col(1) = position_;
    ctrl.col(2) = position_ + dt * velocity_;
    ctrl.rightCols(3).colwise() = goal_;
    optimizer_.setLocalTargetPt(goal_);
    optimizer_.initControlPoints(ctrl, true);
    if (!optimizer_.BsplineOptimizeTrajRebound(ctrl, dt) || !ctrl.allFinite()) return false;
    // Uniform cubic derivative control points bound speed and acceleration everywhere.
    double peak_v = 0, peak_a = 0;
    for (Eigen::Index i = 1; i < ctrl.cols(); ++i) {
      peak_v = std::max(peak_v, (ctrl.col(i) - ctrl.col(i - 1)).norm() / dt);
      if (i >= 2) peak_a = std::max(peak_a, (ctrl.col(i) - 2 * ctrl.col(i - 1) + ctrl.col(i - 2)).norm() / (dt * dt));
    }
    dt *= std::max({1.0, peak_v / speed_, std::sqrt(peak_a / acceleration_)});
    pos_.setUniformBspline(ctrl, 3, dt);
    vel_ = pos_.getDerivative();
    acc_ = vel_.getDerivative();
    duration_ = pos_.getTimeSum();
    if (!std::isfinite(duration_) || duration_ > 60 || !routeClear(0) || !fresh()) return false;
    start_ = node_->now();
    if (debug_paths_) {
      nav_msgs::msg::Path path;
      path.header.frame_id = "odom";
      path.header.stamp = start_;
      constexpr double sample_dt = 0.1;
      for (double t = 0; t < duration_; t += sample_dt) {
        geometry_msgs::msg::PoseStamped pose;
        pose.header = path.header;
        assign(pose.pose.position, pos_.evaluateDeBoorT(t));
        pose.pose.orientation.w = 1.0;
        path.poses.push_back(pose);
      }
      geometry_msgs::msg::PoseStamped last;
      last.header = path.header;
      assign(last.pose.position, pos_.evaluateDeBoorT(duration_));
      last.pose.orientation.w = 1.0;
      path.poses.push_back(last);
      debug_paths_->publish(path);
    }
    map_updated_ = false;
    return true;
  }
  void goal(const Goal::ConstSharedPtr msg) {
    if (active_) { status("rejected:busy"); return; }
    if (msg->header.frame_id != "odom" || !recent(rclcpp::Time(msg->header.stamp))) { status("rejected:goal_frame_or_stamp"); return; }
    if (!fresh()) { status("rejected:stale_lidar_or_odom"); return; }
    const Vec target = xyz(msg->pose.position);
    const double d = (target - position_).norm();
    if (!target.allFinite() || d > max_goal_) { status("rejected:outside_local_horizon"); return; }
    const bool target_blocked = map_->getInflateOccupancy(target);
    const bool position_blocked = map_->getInflateOccupancy(position_);
    if (const char *snapshot = std::getenv("VLN_MAP_SNAPSHOT")) {
      const bool saved = map_->writeDiagnosticSlice(snapshot, target.z());
      RCLCPP_INFO(node_->get_logger(), "diagnostic occupancy slice %s: %s", saved ? "saved" : "failed", snapshot);
    }
    if (target_blocked || position_blocked) {
      RCLCPP_INFO(node_->get_logger(), "goal map check: goal_blocked=%d start_blocked=%d goal_reason=%d start_reason=%d", target_blocked, position_blocked, map_->occupancyDiagnostic(target), map_->occupancyDiagnostic(position_));
      status("rejected:unknown_or_occupied"); return;
    }
    if (d <= tolerance_ && velocity_.norm() <= 0.15) { status("accepted"); status("reached"); return; }
    goal_ = target;
    if (!plan()) { status("rejected:no_safe_trajectory"); return; }
    active_ = true;
    command_yaw_ = yaw_;
    ++number_;
    status("accepted");
  }
  void tick() {
    if (!active_) return;
    auto stop = [this](const char *why) { active_ = false; status(why); };
    if (!fresh()) { stop("failed:stale_lidar_or_odom"); return; }
    double t = (node_->now() - start_).seconds();
    if (t < 0 || t > duration_ + settle_) { stop("failed:tracking_timeout"); return; }
    if (map_->getInflateOccupancy(position_)) { stop("failed:unknown_or_occupied"); return; }
    if (map_updated_) {
      map_updated_ = false;
      if (!routeClear(t)) {
        if (!plan()) { stop("failed:no_safe_trajectory"); return; }
        t = 0;
      }
    }
    const Vec p = pos_.evaluateDeBoorT(std::min(t, duration_));
    if ((p - position_).norm() > tracking_error_) { stop("failed:tracking_error"); return; }
    Command cmd;
    cmd.header.frame_id = "odom";
    cmd.header.stamp = node_->now();
    cmd.trajectory_flag = Command::TRAJECTORY_STATUS_READY;
    cmd.trajectory_id = number_;
    cmd.yaw = command_yaw_;
    assign(cmd.position, p);
    if (t < duration_) {
      assign(cmd.velocity, vel_.evaluateDeBoorT(t));
      assign(cmd.acceleration, acc_.evaluateDeBoorT(t));
    }
    commands_->publish(cmd);
    if ((position_ - goal_).norm() <= tolerance_ && velocity_.norm() <= 0.15 && t >= duration_)
      stop("reached");
  }
public:
  explicit Planner(rclcpp::Node::SharedPtr node)
    : node_(node), tf_(node->get_clock()), listener_(tf_, node, false),
      clouds_(node.get(), "cloud", rmw_qos_profile_sensor_data), odometry_(node.get(), "odom", rmw_qos_profile_sensor_data),
      sync_(Policy(6), clouds_, odometry_) {
    const auto param = [this](const char *key, double val) { return node_->declare_parameter<double>(key, val); };
    blind_ = param("blind_m", 0.5); ray_limit_ = param("ray_limit_m", 6); sensor_limit_ = param("sensor_limit_m", 40);
    const double low = param("native_fov_min_deg", -7), high = param("native_fov_max_deg", 52);
    sin_min_ = std::sin(low * M_PI / 180); sin_max_ = std::sin(high * M_PI / 180);
    timeout_ = param("sensor_timeout_s", 0.5); max_goal_ = param("max_goal_m", 3);
    tolerance_ = param("goal_tolerance_m", 0.15); settle_ = param("settle_timeout_s", 3);
    tracking_error_ = param("max_tracking_error_m", 0.5);
    optimizer_.setParam(node);
    speed_ = node_->get_parameter("optimization/max_vel").as_double();
    acceleration_ = node_->get_parameter("optimization/max_acc").as_double();
    const double resolution = param("resolution_m", 0.20), padding = param("clearance_m", 0.12);
    const double diameter = param("body_diagonal_m", 0.49);
    const double free_memory = param("free_memory_s", 3.0);
    if (!(0 < blind_ && blind_ < ray_limit_ && ray_limit_ <= sensor_limit_ && sensor_limit_ <= 100 &&
        -90 <= low && low < high && high <= 90 && timeout_ > 0 && timeout_ <= 2 && tolerance_ > 0 &&
        tolerance_ < max_goal_ && max_goal_ <= ray_limit_ && settle_ > 0 && tracking_error_ > 0 && speed_ > 0 &&
        acceleration_ > 0 && diameter > 0 && padding >= 0 && free_memory >= 0.1 && free_memory <= 30 &&
        optimizer_.getOrder() == 3))
      throw std::invalid_argument("Invalid lidar geometry, freshness, motion or optimizer limits");
    map_ = std::make_shared<GridMap>(resolution, Eigen::Vector3i(240, 240, 64), diameter / 2 + padding,
                                     static_cast<unsigned>(1000 * free_memory));
    optimizer_.setEnvironment(map_);
    optimizer_.setSwarmTrajs(&other_vehicles_);
    optimizer_.setDroneId(0);
    optimizer_.a_star_ = std::make_shared<AStar>();
    optimizer_.a_star_->initGridMap(map_, Eigen::Vector3i(81, 81, 61));
    sync_.setMaxIntervalDuration(rclcpp::Duration::from_seconds(0.05));
    sync_.registerCallback(std::bind(&Planner::scan, this, std::placeholders::_1, std::placeholders::_2));
    goals_ = node_->create_subscription<Goal>("/vln/goal", 1, std::bind(&Planner::goal, this, std::placeholders::_1));
    commands_ = node_->create_publisher<Command>("/vln/pos_cmd", 1);
    if (node_->declare_parameter<bool>("publish_debug_path", false))
      debug_paths_ = node_->create_publisher<nav_msgs::msg::Path>("/vln/debug_path", 1);
    statuses_ = node_->create_publisher<std_msgs::msg::String>("/vln/goal_status", 10);
    timer_ = node_->create_wall_timer(std::chrono::milliseconds(20), std::bind(&Planner::tick, this));
  }
};

int main(int argc, char **argv) {
  rclcpp::init(argc, argv);
  auto node = std::make_shared<rclcpp::Node>("lidar_planner");
  Planner planner(node);
  rclcpp::spin(node);
  rclcpp::shutdown();
}
