#include <plan_env/grid_map.h>
#include <algorithm>
#include <cmath>
#include <limits>
#include <fstream>
#include <iomanip>
#include <stdexcept>

GridMap::GridMap(double resolution, Id dimensions, double radius, unsigned free_memory_ms)
    : resolution_(resolution), size_(dimensions), free_memory_ms_(free_memory_ms) {
  if (!std::isfinite(resolution) || resolution < 0.05 || !std::isfinite(radius) || radius <= 0 ||
      radius / resolution > 12 || dimensions.minCoeff() < 4 || dimensions.maxCoeff() > 512 ||
      dimensions.cast<double>().prod() > 16000000 || !free_memory_ms)
    throw std::invalid_argument("Invalid lidar grid dimensions, resolution, inflation or free-space memory");
  cells_.resize(size_.prod());
  const int n = static_cast<int>(std::ceil(radius / resolution)) + 1;
  for (int x = -n; x <= n; ++x)
    for (int y = -n; y <= n; ++y)
      for (int z = -n; z <= n; ++z) {
        const Id delta(x, y, z);
        if ((delta.cwiseAbs().array() - 1).max(0).matrix().cast<double>().norm() * resolution <= radius)
          kernel_.push_back(delta);
      }
}

bool GridMap::inside(const Id &i) const {
  return (i.array() >= 0).all() && (i.array() < size_.array()).all();
}

bool GridMap::contains(const Vec &p) const {
  const auto q = (p - lower_).eval();
  return (q.array() >= 0).all() && (q.array() < size_.cast<double>().array() * resolution_).all();
}

bool GridMap::getInflateOccupancy(const Vec &p) const {
  if (!initialized_ || !contains(p)) return true;
  const Cell &c = cells_[offset(index(p))];
  return c.inflated || c.evidence >= 0 || stamp_ms_ - c.last_free > free_memory_ms_;
}

// Diagnostic only: 0 free, 1 inflated obstacle, 2 unknown, 3 stale, 4 outside map.
int GridMap::occupancyDiagnostic(const Vec &p) const {
  if (!initialized_ || !contains(p)) return 4;
  const Cell &c = cells_[offset(index(p))];
  if (c.inflated) return 1;
  if (c.evidence >= 0) return 2;
  if (stamp_ms_ - c.last_free > free_memory_ms_) return 3;
  return 0;
}

// Optional diagnostic snapshot, called synchronously from the planner goal callback.
// It does not update evidence or alter the planner's occupancy checks.
bool GridMap::writeDiagnosticSlice(const std::string &path, double z) const {
  if (!initialized_ || !std::isfinite(z)) return false;
  const int iz = static_cast<int>(std::floor((z - lower_.z()) / resolution_));
  if (iz < 0 || iz >= size_.z()) return false;
  std::ofstream out(path);
  if (!out) return false;
  out << std::setprecision(17);
  out << "# resolution_m," << resolution_ << "\n# lower_x_m," << lower_.x()
      << "\n# lower_y_m," << lower_.y() << "\n# lower_z_m," << lower_.z()
      << "\n# slice_z_index," << iz << "\n# slice_z_min_m," << lower_.z() + iz * resolution_
      << "\n# slice_z_max_m," << lower_.z() + (iz + 1) * resolution_
      << "\n# requested_z_m," << z << "\n# map_stamp_ms," << stamp_ms_
      << "\n# free_memory_ms," << free_memory_ms_ << "\n";
  out << "ix,iy,x_center_m,y_center_m,evidence,inflated_count,last_free_ms,age_ms,occupancy_reason\n";
  for (int x = 0; x < size_.x(); ++x) for (int y = 0; y < size_.y(); ++y) {
    const Id id(x,y,iz); const Cell &c = cells_[offset(id)];
    const uint32_t age = stamp_ms_ - c.last_free;
    const int reason = c.inflated ? 1 : c.evidence >= 0 ? 2 : age > free_memory_ms_ ? 3 : 0;
    out << x << ',' << y << ',' << lower_.x() + (x + .5) * resolution_ << ','
        << lower_.y() + (y + .5) * resolution_ << ',' << static_cast<int>(c.evidence) << ','
        << c.inflated << ',' << c.last_free << ',' << age << ',' << reason << '\n';
  }
  return static_cast<bool>(out);
}

bool GridMap::beginScan(const Vec &sensor, uint32_t stamp_ms) {
  if (!initialized_) lower_ = sensor - (size_.cast<double>().array() / 2.0 + 0.5).matrix() * resolution_;
  if (!contains(sensor)) return false;
  initialized_ = true;
  stamp_ms_ = stamp_ms;
  return true;
}

void GridMap::observe(const Id &id, uint8_t observation) {
  const int k = offset(id);
  auto &cell = cells_[k];
  if (!cell.pending) changed_.push_back(k);
  cell.pending = std::max(cell.pending, observation);
}

void GridMap::ray(const Vec &origin, const Vec &end, bool hit) {
  const Vec a = (origin - lower_) / resolution_;
  const Vec b = (end - lower_) / resolution_;
  const Vec d = b - a;
  Id i = a.array().floor().cast<int>();
  const Id stop = b.array().floor().cast<int>();
  Id step;
  Vec next, delta;
  for (int k = 0; k < 3; ++k) {
    step[k] = (d[k] > 0) - (d[k] < 0);
    delta[k] = step[k] ? std::abs(1.0 / d[k]) : std::numeric_limits<double>::infinity();
    next[k] = step[k] ? (i[k] + (step[k] > 0) - a[k]) / d[k] : delta[k];
  }
  while (inside(i)) {
    if (i == stop) {
      observe(i, hit ? 2 : 1);
      return;
    }
    observe(i, 1);
    const double t = next.minCoeff();
    for (int k = 0; k < 3; ++k) {
      if (next[k] <= t && i[k] != stop[k]) {
        i[k] += step[k];
        next[k] += delta[k];
      }
      if (i[k] == stop[k]) next[k] = std::numeric_limits<double>::infinity();
    }
  }
}

void GridMap::finishScan(const Vec &body) {
  if (contains(body)) {
    const Id id = index(body);
    if (cells_[offset(id)].evidence <= 0) observe(id, 1);
  }
  for (int k : changed_) {
    auto &cell = cells_[k];
    const bool occupied = cell.evidence > 0;
    if (cell.pending == 2) cell.evidence = 3;
    else if (cell.evidence > 1) --cell.evidence;
    else { cell.evidence = -1; cell.last_free = stamp_ms_; }
    cell.pending = 0;
    if ((cell.evidence > 0) == occupied) continue;
    const Id id(k / (size_.z() * size_.y()), k / size_.z() % size_.y(), k % size_.z());
    for (const Id &delta : kernel_) {
      const Id near = id + delta;
      if (inside(near)) cells_[offset(near)].inflated += occupied ? -1 : 1;
    }
  }
  changed_.clear();
}
