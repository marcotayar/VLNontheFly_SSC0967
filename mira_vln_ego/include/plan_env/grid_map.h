#pragma once

#include <Eigen/Geometry>
#include <cstdint>
#include <memory>
#include <vector>
#include <string>

class GridMap {
public:
  using Ptr = std::shared_ptr<GridMap>;
  using Vec = Eigen::Vector3d;
  using Id = Eigen::Vector3i;

  GridMap(double resolution, Id dimensions, double radius, unsigned free_memory_ms);
  double getResolution() const { return resolution_; }
  bool getInflateOccupancy(const Vec &p) const;
  int occupancyDiagnostic(const Vec &p) const;
  bool writeDiagnosticSlice(const std::string &path, double z) const;
  bool beginScan(const Vec &sensor, uint32_t stamp_ms);
  void ray(const Vec &origin, const Vec &end, bool hit);
  void finishScan(const Vec &body);

private:
  struct Cell {
    uint32_t last_free = 0;
    uint16_t inflated = 0;
    int8_t evidence = 0;
    uint8_t pending = 0;
  };
  double resolution_;
  Id size_;
  unsigned free_memory_ms_;
  Vec lower_ = Vec::Zero();
  uint32_t stamp_ms_ = 0;
  bool initialized_ = false;
  std::vector<Cell> cells_;
  std::vector<int> changed_;
  std::vector<Id> kernel_;
  bool inside(const Id &i) const;
  bool contains(const Vec &p) const;
  int offset(const Id &i) const { return (i.x() * size_.y() + i.y()) * size_.z() + i.z(); }
  Id index(const Vec &p) const { return ((p - lower_) / resolution_).array().floor().cast<int>(); }
  void observe(const Id &id, uint8_t observation);
};
