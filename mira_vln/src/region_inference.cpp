// SPDX-License-Identifier: MIT
// Adapted from VLNontheFly_SSC0967/edgellm_vlm_ros (MIT).
#include <chrono>
#include <cmath>
#include <cstdlib>
#include <memory>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <utility>

#include <cuda_runtime_api.h>
#include <cv_bridge/cv_bridge.h>
#include <nlohmann/json.hpp>
#include <opencv2/imgproc.hpp>
#include <rclcpp/rclcpp.hpp>
#include <sensor_msgs/image_encodings.hpp>
#include <sensor_msgs/msg/image.hpp>
#include <std_msgs/msg/string.hpp>

#include "common/tensor.h"
#include "common/trtUtils.h"
#include "runtime/imageUtils.h"
#include "runtime/llmInferenceRuntime.h"
#include "runtime/llmRuntimeUtils.h"

namespace rt = trt_edgellm::rt;
using Image = sensor_msgs::msg::Image;

class RegionInference final : public rclcpp::Node {
public:
  RegionInference() : Node("region_inference") {
    const auto topic = declare_parameter<std::string>("image_topic", "/front_camera/rect/image_rect");
    const auto target = declare_parameter<std::string>("target_object", "");
    const auto engines = declare_parameter<std::string>("engine_dir", "");
    const auto visual = declare_parameter<std::string>("multimodal_engine_dir", "");
    const auto plugin = declare_parameter<std::string>("plugin_path", "");
    const double hz = declare_parameter<double>("max_rate_hz", 0.5);
    if (!std::isfinite(hz) || hz <= 0) throw std::invalid_argument("max_rate_hz must be positive");
    interval_ = std::chrono::duration<double>(1.0 / hz);
    if (target.find_first_not_of(" \t\r\n") == std::string::npos || engines.empty() || visual.empty()) {
      throw std::invalid_argument("Set target_object, engine_dir and multimodal_engine_dir");
    }
    if (!plugin.empty() && setenv("EDGELLM_PLUGIN_PATH", plugin.c_str(), 1) != 0) {
      throw std::runtime_error("Cannot configure EDGELLM_PLUGIN_PATH");
    }
    plugin_ = trt_edgellm::loadEdgellmPluginLib();
    if (!plugin_) throw std::runtime_error("Cannot load TensorRT Edge-LLM plugin");
    const auto status = cudaStreamCreate(&stream_);
    if (status != cudaSuccess) throw std::runtime_error(cudaGetErrorString(status));
    std::unordered_map<std::string, std::string> lora_weights;
    runtime_ = std::make_unique<rt::LLMInferenceRuntime>(engines, visual, lora_weights, stream_);
    runtime_->captureDecodingCUDAGraph(stream_);
    question_ = "Which region contains the " + target + "? Return JSON only.";
    result_ = create_publisher<std_msgs::msg::String>("~/result", 1);
    images_ = create_subscription<Image>(topic, rclcpp::SensorDataQoS().keep_last(1),
      [this](Image::ConstSharedPtr image) { infer(image); });
  }

  ~RegionInference() override {
    runtime_.reset();
    cudaStreamDestroy(stream_);
  }

private:
  void infer(const Image::ConstSharedPtr &image) {
    namespace enc = sensor_msgs::image_encodings;
    if (image->encoding != enc::BGR8 && image->encoding != enc::RGB8) {
      RCLCPP_WARN_THROTTLE(get_logger(), *get_clock(), 5000, "Expected a rectified rgb8/bgr8 image");
      return;
    }
    const auto now = std::chrono::steady_clock::now();
    if (now - previous_ < interval_) return;
    previous_ = now;
    const auto frame = cv_bridge::toCvShare(image);
    rt::Tensor tensor(rt::Coords{frame->image.rows, frame->image.cols, 3}, rt::DeviceType::kCPU,
                      nvinfer1::DataType::kUINT8, "mira_rgb");
    cv::Mat rgb(frame->image.size(), CV_8UC3, tensor.dataPointer<unsigned char>());
    if (image->encoding == enc::BGR8) cv::cvtColor(frame->image, rgb, cv::COLOR_BGR2RGB);
    else frame->image.copyTo(rgb);

    rt::Message system;
    system.role = "system";
    system.contents.push_back({"text", "Divide the image into a 3x3 grid. Row by row the region names are "
      "TOP-LEFT, TOP-CENTER, TOP-RIGHT, MIDDLE-LEFT, CENTER, MIDDLE-RIGHT, BOTTOM-LEFT, BOTTOM-CENTER, "
      "BOTTOM-RIGHT. Report the one region containing the requested object. Return only JSON of the form "
      "{\"region\":\"CENTER\",\"confidence\":0.8}. Confidence is between 0 and 1. When the object is "
      "not visible return {\"region\":\"NONE\",\"confidence\":0.0}."});
    rt::Message user;
    user.role = "user";
    user.contents.push_back({"image", ""});
    user.contents.push_back({"text", question_});
    rt::LLMGenerationRequest request;
    request.temperature = 0.5F;
    request.topP = 0.9F;
    request.topK = 40;
    request.maxGenerateLength = 48;
    request.applyChatTemplate = true;
    request.addGenerationPrompt = true;
    request.enableThinking = false;
    request.disableSpecDecode = true;
    auto &slot = request.requests.emplace_back();
    slot.messages.push_back(std::move(system));
    slot.messages.push_back(std::move(user));
    slot.imageBuffers.push_back(rt::imageUtils::ImageData(std::move(tensor)));
    rt::LLMGenerationResponse response;
    if (!runtime_->handleRequest(request, response, stream_) || response.outputTexts.empty()) {
      RCLCPP_ERROR(get_logger(), "Edge-LLM returned no result");
      return;
    }
    const auto &stamp = image->header.stamp;
    std_msgs::msg::String msg;
    msg.data = nlohmann::json{{"stamp_sec", stamp.sec}, {"stamp_nanosec", stamp.nanosec},
      {"frame_id", image->header.frame_id}, {"image_width", image->width}, {"image_height", image->height},
      {"source_encoding", image->encoding}, {"prompt_mode", "region"}, {"text", response.outputTexts.front()}}.dump();
    result_->publish(msg);
  }

  std::string question_;
  std::unique_ptr<void, trt_edgellm::DlDeleter> plugin_;
  std::chrono::duration<double> interval_{};
  std::chrono::steady_clock::time_point previous_{};
  cudaStream_t stream_{};
  std::unique_ptr<rt::LLMInferenceRuntime> runtime_;
  rclcpp::Publisher<std_msgs::msg::String>::SharedPtr result_;
  rclcpp::Subscription<Image>::SharedPtr images_;
};

int main(int argc, char **argv) {
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<RegionInference>());
  rclcpp::shutdown();
}
