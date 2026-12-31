#pragma once

#include "core/math_types.hpp"
#include "dmx/rig_decoder.hpp"
#include "scene/model_loader.hpp"

#include <array>
#include <cstddef>
#include <cstdint>
#include <string_view>
#include <vector>

namespace e3d::dx12 {

// Procedural display bodies authored for this project (metres, +Y up). They are
// generic reference shapes, not manufacturer CAD.
enum class DeviceMesh : uint8_t {
    MovingBase, MovingYoke, MovingHead, MovingLens,
    ParBase, ParHead, ParLens,
    BarBase, BarHead, BarLens,
    StrobeBase, StrobeHead, StrobeLens,
    Projector, Laser, FireworkRack, DronePad, Nozzle,
    Count
};
inline constexpr std::size_t kDeviceMeshCount = static_cast<std::size_t>(DeviceMesh::Count);

// Reference chassis of the Projector mesh: width, height, length. Scale by the ratio to draw another size.
inline constexpr glm::vec3 kProjectorBodySize{0.66f, 0.35f, 0.83f};

void build_device_mesh(DeviceMesh id, std::vector<PbrVertex>& vertices, std::vector<uint32_t>& indices);

struct StageParts {
    DeviceMesh base;
    DeviceMesh yoke; // Count when the family has no panning yoke.
    DeviceMesh head;
    DeviceMesh lens;
    float pivot_height;
    float lens_offset;
};

// Stage luminaires get an articulated body and a directional beam.
[[nodiscard]] bool is_stage_family(std::string_view family) noexcept;
[[nodiscard]] StageParts stage_parts(std::string_view family) noexcept;

struct StagePose {
    glm::mat4 root{1.0f};
    glm::mat4 yoke{1.0f}; // root with pan
    glm::mat4 head{1.0f}; // yoke with tilt about the pivot
    glm::vec3 lens_position{0.0f};
    glm::vec3 direction{0.0f, 1.0f, 0.0f};
};

// motor_x is pan about the fixture's up axis, motor_y is tilt.
[[nodiscard]] StagePose stage_fixture_pose(const FixtureRuntime& fixture);

} // namespace e3d::dx12
