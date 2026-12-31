#include "scene/device_meshes.hpp"

#include <algorithm>
#include <cmath>

namespace e3d::dx12 {
namespace {

constexpr float kTau = 6.28318530717958647692f;

struct Paint {
    glm::vec3 color;
    float metallic;
    float roughness;
};

constexpr Paint kShell{{0.045f, 0.048f, 0.055f}, 0.55f, 0.42f};
constexpr Paint kPanel{{0.11f, 0.12f, 0.135f}, 0.50f, 0.50f};
constexpr Paint kSteel{{0.45f, 0.47f, 0.50f}, 0.85f, 0.30f};
constexpr Paint kBlack{{0.008f, 0.008f, 0.010f}, 0.20f, 0.65f};
constexpr Paint kGlass{{0.55f, 0.62f, 0.72f}, 0.10f, 0.08f};
constexpr Paint kRed{{0.45f, 0.02f, 0.015f}, 0.20f, 0.40f};

struct Builder {
    std::vector<PbrVertex>& vertices;
    std::vector<uint32_t>& indices;

    void vertex(const glm::vec3& p, const glm::vec3& n, const Paint& paint) {
        PbrVertex v{};
        v.pos[0] = p.x; v.pos[1] = p.y; v.pos[2] = p.z;
        v.normal[0] = n.x; v.normal[1] = n.y; v.normal[2] = n.z;
        v.color[0] = paint.color.r; v.color[1] = paint.color.g; v.color[2] = paint.color.b;
        v.metallic = paint.metallic;
        v.roughness = paint.roughness;
        vertices.push_back(v);
    }

    // Counter-clockwise seen from the side the normal points to.
    void quad(const glm::vec3& a, const glm::vec3& b, const glm::vec3& c, const glm::vec3& d, const Paint& paint) {
        const glm::vec3 n = glm::normalize(glm::cross(b - a, c - a));
        const auto base = static_cast<uint32_t>(vertices.size());
        vertex(a, n, paint);
        vertex(b, n, paint);
        vertex(c, n, paint);
        vertex(d, n, paint);
        indices.insert(indices.end(), {base, base + 1, base + 2, base, base + 2, base + 3});
    }

    void box(const glm::vec3& c, const glm::vec3& size, const Paint& paint) {
        const glm::vec3 h = size * 0.5f;
        const auto p = [&](int x, int y, int z) {
            return c + glm::vec3(static_cast<float>(x) * h.x, static_cast<float>(y) * h.y, static_cast<float>(z) * h.z);
        };
        quad(p(-1, -1, 1), p(1, -1, 1), p(1, 1, 1), p(-1, 1, 1), paint);
        quad(p(1, -1, -1), p(-1, -1, -1), p(-1, 1, -1), p(1, 1, -1), paint);
        quad(p(1, -1, 1), p(1, -1, -1), p(1, 1, -1), p(1, 1, 1), paint);
        quad(p(-1, -1, -1), p(-1, -1, 1), p(-1, 1, 1), p(-1, 1, -1), paint);
        quad(p(-1, 1, 1), p(1, 1, 1), p(1, 1, -1), p(-1, 1, -1), paint);
        quad(p(-1, -1, -1), p(1, -1, -1), p(1, -1, 1), p(-1, -1, 1), paint);
    }

    // Capped cylinder or cone from `from` to `to`.
    void tube(const glm::vec3& from, const glm::vec3& to, float radius_from, float radius_to,
              const Paint& paint, int segments = 20) {
        const glm::vec3 axis = glm::normalize(to - from);
        const glm::vec3 seed = std::abs(axis.y) < 0.9f ? glm::vec3(0.0f, 1.0f, 0.0f) : glm::vec3(1.0f, 0.0f, 0.0f);
        const glm::vec3 u = glm::normalize(glm::cross(seed, axis));
        const glm::vec3 v = glm::cross(axis, u);
        for (int i = 0; i < segments; ++i) {
            const float a0 = kTau * static_cast<float>(i) / static_cast<float>(segments);
            const float a1 = kTau * static_cast<float>(i + 1) / static_cast<float>(segments);
            const glm::vec3 r0 = u * std::cos(a0) + v * std::sin(a0);
            const glm::vec3 r1 = u * std::cos(a1) + v * std::sin(a1);
            const auto base = static_cast<uint32_t>(vertices.size());
            vertex(from + r0 * radius_from, r0, paint);
            vertex(from + r1 * radius_from, r1, paint);
            vertex(to + r1 * radius_to, r1, paint);
            vertex(to + r0 * radius_to, r0, paint);
            indices.insert(indices.end(), {base, base + 1, base + 2, base, base + 2, base + 3});
            const auto cap = static_cast<uint32_t>(vertices.size());
            vertex(to, axis, paint);
            vertex(to + r0 * radius_to, axis, paint);
            vertex(to + r1 * radius_to, axis, paint);
            vertex(from, -axis, paint);
            vertex(from + r1 * radius_from, -axis, paint);
            vertex(from + r0 * radius_from, -axis, paint);
            indices.insert(indices.end(), {cap, cap + 1, cap + 2, cap + 3, cap + 4, cap + 5});
        }
    }
};

void build_moving_light(Builder& b, DeviceMesh id) {
    switch (id) {
    case DeviceMesh::MovingBase:
        b.box({0.0f, 0.075f, 0.0f}, {0.38f, 0.13f, 0.30f}, kShell);
        b.box({0.0f, 0.070f, 0.153f}, {0.16f, 0.055f, 0.006f}, kBlack);  // display window
        for (float x : {-0.15f, 0.15f}) {
            b.box({x, 0.075f, 0.165f}, {0.025f, 0.09f, 0.03f}, kSteel);   // handles
            for (float z : {-0.11f, 0.11f}) b.tube({x, 0.0f, z}, {x, 0.012f, z}, 0.022f, 0.022f, kBlack, 10);
        }
        b.tube({0.0f, 0.14f, 0.0f}, {0.0f, 0.165f, 0.0f}, 0.085f, 0.085f, kSteel);
        break;
    case DeviceMesh::MovingYoke:
        b.box({0.0f, 0.19f, 0.0f}, {0.40f, 0.05f, 0.13f}, kShell);
        for (float x : {-0.175f, 0.175f}) {
            b.box({x, 0.315f, 0.0f}, {0.05f, 0.21f, 0.115f}, kShell);
            b.tube({x - 0.03f, 0.42f, 0.0f}, {x + 0.03f, 0.42f, 0.0f}, 0.058f, 0.058f, kPanel);
        }
        break;
    case DeviceMesh::MovingHead:
        // Modelled around the tilt pivot, lens toward +Y.
        b.tube({0.0f, -0.16f, 0.0f}, {0.0f, -0.10f, 0.0f}, 0.085f, 0.125f, kShell, 28);
        b.tube({0.0f, -0.10f, 0.0f}, {0.0f, 0.12f, 0.0f}, 0.125f, 0.125f, kShell, 28);
        b.tube({0.0f, 0.12f, 0.0f}, {0.0f, 0.175f, 0.0f}, 0.138f, 0.138f, kPanel, 28);
        for (float y : {-0.07f, -0.045f, -0.02f, 0.005f}) {
            b.tube({0.0f, y, 0.0f}, {0.0f, y + 0.008f, 0.0f}, 0.131f, 0.131f, kBlack, 28);  // cooling slots
        }
        break;
    default:
        b.tube({0.0f, 0.176f, 0.0f}, {0.0f, 0.186f, 0.0f}, 0.112f, 0.096f, kGlass, 28);
        break;
    }
}

void build_par(Builder& b, DeviceMesh id) {
    if (id == DeviceMesh::ParBase) {
        b.box({0.0f, 0.012f, 0.0f}, {0.34f, 0.024f, 0.09f}, kSteel);
        for (float x : {-0.16f, 0.16f}) b.box({x, 0.11f, 0.0f}, {0.018f, 0.20f, 0.05f}, kSteel);
    } else if (id == DeviceMesh::ParHead) {
        b.tube({0.0f, -0.10f, 0.0f}, {0.0f, 0.08f, 0.0f}, 0.135f, 0.135f, kShell, 24);
        for (float y : {-0.135f, -0.12f, -0.105f}) b.tube({0.0f, y, 0.0f}, {0.0f, y + 0.008f, 0.0f}, 0.11f, 0.11f, kPanel, 24);
        b.tube({0.0f, 0.08f, 0.0f}, {0.0f, 0.10f, 0.0f}, 0.145f, 0.145f, kPanel, 24);
        for (float x : {-0.147f, 0.147f}) b.tube({x - 0.012f, 0.0f, 0.0f}, {x + 0.012f, 0.0f, 0.0f}, 0.026f, 0.026f, kBlack, 12);
    } else {
        b.tube({0.0f, 0.101f, 0.0f}, {0.0f, 0.106f, 0.0f}, 0.022f, 0.022f, kGlass, 12);
        for (int ring = 1; ring <= 2; ++ring) {
            const int count = ring * 6;
            const float radius = static_cast<float>(ring) * 0.052f;
            for (int i = 0; i < count; ++i) {
                const float a = kTau * static_cast<float>(i) / static_cast<float>(count);
                const glm::vec3 c(radius * std::cos(a), 0.101f, radius * std::sin(a));
                b.tube(c, c + glm::vec3(0.0f, 0.005f, 0.0f), 0.021f, 0.021f, kGlass, 10);
            }
        }
    }
}

void build_bar(Builder& b, DeviceMesh id) {
    if (id == DeviceMesh::BarBase) {
        for (float x : {-0.47f, 0.47f}) {
            b.box({x, 0.008f, 0.0f}, {0.07f, 0.016f, 0.16f}, kSteel);
            b.box({x * 1.085f, 0.06f, 0.0f}, {0.012f, 0.11f, 0.05f}, kSteel);
        }
    } else if (id == DeviceMesh::BarHead) {
        b.box({0.0f, 0.0f, 0.0f}, {1.0f, 0.085f, 0.11f}, kShell);
        for (float x : {-0.505f, 0.505f}) b.box({x, 0.0f, 0.0f}, {0.016f, 0.095f, 0.12f}, kPanel);
        b.box({0.0f, -0.048f, 0.0f}, {0.60f, 0.014f, 0.07f}, kPanel);
    } else {
        for (int i = 0; i < 12; ++i) {
            const float x = -0.44f + 0.08f * static_cast<float>(i);
            b.tube({x, 0.043f, 0.0f}, {x, 0.052f, 0.0f}, 0.031f, 0.026f, kGlass, 14);
        }
    }
}

void build_strobe(Builder& b, DeviceMesh id) {
    if (id == DeviceMesh::StrobeBase) {
        b.box({0.0f, 0.012f, 0.0f}, {0.52f, 0.024f, 0.10f}, kSteel);
        for (float x : {-0.248f, 0.248f}) b.box({x, 0.10f, 0.0f}, {0.022f, 0.19f, 0.05f}, kSteel);
    } else if (id == DeviceMesh::StrobeHead) {
        b.box({0.0f, -0.015f, 0.0f}, {0.46f, 0.11f, 0.26f}, kShell);
        for (int i = 0; i < 9; ++i) {
            b.box({-0.16f + 0.04f * static_cast<float>(i), -0.075f, 0.0f}, {0.012f, 0.012f, 0.22f}, kPanel);
        }
        b.box({0.0f, 0.047f, 0.0f}, {0.46f, 0.014f, 0.26f}, kPanel);
    } else {
        b.box({0.0f, 0.058f, 0.0f}, {0.42f, 0.008f, 0.045f}, kGlass);  // flash tube
        for (float z : {-0.072f, 0.072f}) {
            for (int i = 0; i < 8; ++i) {
                b.box({-0.175f + 0.05f * static_cast<float>(i), 0.058f, z}, {0.038f, 0.008f, 0.065f}, kGlass);
            }
        }
    }
}

// Lens front sits at the origin and the body extends toward +Z, so the projection starts at the lens.
void build_projector(Builder& b) {
    const glm::vec3 size = kProjectorBodySize;
    const float front = 0.14f;
    const float back = front + size.z;
    const float mid = front + size.z * 0.5f;
    const float hw = size.x * 0.5f;
    const float hh = size.y * 0.5f;
    b.box({0.0f, 0.0f, mid}, {size.x, size.y, size.z}, kShell);
    b.box({0.0f, hh + 0.006f, mid + 0.02f}, {size.x * 0.86f, 0.012f, size.z * 0.82f}, kPanel);
    b.box({0.0f, hh + 0.014f, mid - 0.18f}, {0.18f, 0.004f, 0.012f}, kRed);
    // Lens barrel and hood.
    b.tube({0.0f, 0.0f, front + 0.01f}, {0.0f, 0.0f, 0.06f}, 0.135f, 0.12f, kPanel, 32);
    b.tube({0.0f, 0.0f, 0.06f}, {0.0f, 0.0f, 0.006f}, 0.11f, 0.105f, kBlack, 32);
    b.tube({0.0f, 0.0f, 0.006f}, {0.0f, 0.0f, 0.0f}, 0.082f, 0.078f, kGlass, 32);
    // Front intakes beside the lens, side louvres and rear exhaust.
    for (int i = 0; i < 9; ++i) {
        const float y = -hh + 0.045f + 0.033f * static_cast<float>(i);
        for (float x : {-0.225f, 0.225f}) b.box({x, y, front - 0.004f}, {0.15f, 0.014f, 0.008f}, kBlack);
        for (float x : {-hw - 0.004f, hw + 0.004f}) b.box({x, y, mid + 0.14f}, {0.008f, 0.014f, 0.40f}, kBlack);
        b.box({-0.15f, y, back + 0.004f}, {0.30f, 0.014f, 0.008f}, kBlack);
    }
    b.box({0.18f, -0.02f, back + 0.006f}, {0.22f, 0.20f, 0.012f}, kPanel);  // input panel
    for (int i = 0; i < 4; ++i) {
        b.box({0.11f + 0.047f * static_cast<float>(i), -0.06f, back + 0.015f}, {0.03f, 0.022f, 0.008f}, kSteel);
    }
    for (float x : {-hw + 0.06f, hw - 0.06f}) {
        for (float z : {front + 0.08f, back - 0.08f}) b.tube({x, -hh, z}, {x, -hh - 0.035f, z}, 0.028f, 0.032f, kSteel, 12);
        // Rigging rails along the lid.
        b.box({x, hh + 0.040f, mid}, {0.022f, 0.022f, size.z * 0.70f}, kSteel);
        for (float z : {mid - size.z * 0.33f, mid + size.z * 0.33f}) b.box({x, hh + 0.018f, z}, {0.022f, 0.024f, 0.03f}, kSteel);
    }
}

void build_laser(Builder& b) {
    b.box({0.0f, 0.0f, 0.04f}, {0.40f, 0.24f, 0.46f}, kShell);
    b.box({0.0f, 0.0f, -0.195f}, {0.30f, 0.16f, 0.012f}, kPanel);
    b.box({0.0f, 0.0f, -0.204f}, {0.18f, 0.075f, 0.008f}, kGlass);  // scan window
    for (int i = 0; i < 6; ++i) b.box({0.0f, 0.123f, -0.08f + 0.055f * static_cast<float>(i)}, {0.30f, 0.008f, 0.018f}, kBlack);
    b.tube({0.17f, 0.12f, 0.20f}, {0.17f, 0.17f, 0.20f}, 0.024f, 0.024f, kRed, 14);  // emergency stop
    for (float x : {-0.23f, 0.23f}) {
        b.box({x, -0.07f, 0.04f}, {0.018f, 0.20f, 0.07f}, kSteel);
        b.tube({x - 0.022f, 0.0f, 0.04f}, {x + 0.022f, 0.0f, 0.04f}, 0.035f, 0.035f, kBlack, 14);
    }
    b.box({0.0f, -0.175f, 0.04f}, {0.48f, 0.018f, 0.09f}, kSteel);
}

void build_firework_rack(Builder& b) {
    b.box({0.0f, 0.025f, 0.0f}, {0.86f, 0.05f, 0.40f}, kSteel);
    for (int i = 0; i < 5; ++i) {
        const float x = -0.34f + 0.17f * static_cast<float>(i);
        const float lean = 0.045f * static_cast<float>(i - 2);
        b.tube({x, 0.05f, 0.0f}, {x + lean, 0.52f, 0.0f}, 0.058f, 0.058f, kShell, 16);
        b.tube({x + lean, 0.52f, 0.0f}, {x + lean * 1.02f, 0.53f, 0.0f}, 0.046f, 0.046f, kBlack, 16);
        b.tube({x + lean * 0.5f, 0.27f, 0.0f}, {x + lean * 0.55f, 0.30f, 0.0f}, 0.064f, 0.064f, kRed, 16);
    }
    for (float z : {-0.17f, 0.17f}) b.box({0.0f, 0.20f, z}, {0.86f, 0.035f, 0.025f}, kSteel);
}

void build_drone_pad(Builder& b) {
    b.box({0.0f, 0.02f, 0.0f}, {1.4f, 0.04f, 1.4f}, kPanel);
    for (float x : {-0.66f, 0.66f}) b.box({x, 0.043f, 0.0f}, {0.04f, 0.006f, 1.32f}, kSteel);
    for (float z : {-0.66f, 0.66f}) b.box({0.0f, 0.043f, z}, {1.28f, 0.006f, 0.04f}, kSteel);
    for (float x : {-0.22f, 0.22f}) b.box({x, 0.043f, 0.0f}, {0.09f, 0.006f, 0.66f}, kRed);
    b.box({0.0f, 0.043f, 0.0f}, {0.35f, 0.006f, 0.09f}, kRed);
    for (float x : {-0.55f, 0.55f}) {
        for (float z : {-0.55f, 0.55f}) b.tube({x, 0.04f, z}, {x, 0.07f, z}, 0.045f, 0.03f, kGlass, 12);
    }
}

void build_nozzle(Builder& b) {
    b.tube({0.0f, 0.0f, 0.0f}, {0.0f, 0.025f, 0.0f}, 0.095f, 0.095f, kSteel, 24);  // flange
    for (int i = 0; i < 6; ++i) {
        const float a = kTau * static_cast<float>(i) / 6.0f;
        const glm::vec3 c(0.074f * std::cos(a), 0.025f, 0.074f * std::sin(a));
        b.tube(c, c + glm::vec3(0.0f, 0.014f, 0.0f), 0.011f, 0.011f, kBlack, 6);    // bolts
    }
    b.tube({0.0f, 0.025f, 0.0f}, {0.0f, 0.13f, 0.0f}, 0.052f, 0.052f, kSteel, 24);
    b.tube({0.0f, 0.085f, 0.0f}, {0.0f, 0.115f, 0.0f}, 0.064f, 0.064f, kPanel, 6);  // union nut
    b.tube({0.0f, 0.13f, 0.0f}, {0.0f, 0.215f, 0.0f}, 0.052f, 0.028f, kSteel, 24);
    b.tube({0.0f, 0.215f, 0.0f}, {0.0f, 0.240f, 0.0f}, 0.033f, 0.033f, kSteel, 24);
    b.tube({0.0f, 0.240f, 0.0f}, {0.0f, 0.243f, 0.0f}, 0.017f, 0.017f, kBlack, 16);
}

float joint_angle(const FixtureRuntime& fixture, const char* kind) {
    if (const auto it = fixture.current_angles_rad.find(kind); it != fixture.current_angles_rad.end()) return it->second;
    if (const auto it = fixture.target_angles_rad.find(kind); it != fixture.target_angles_rad.end()) return it->second;
    return 0.0f;
}

} // namespace

void build_device_mesh(DeviceMesh id, std::vector<PbrVertex>& vertices, std::vector<uint32_t>& indices) {
    vertices.clear();
    indices.clear();
    Builder b{vertices, indices};
    switch (id) {
    case DeviceMesh::MovingBase:
    case DeviceMesh::MovingYoke:
    case DeviceMesh::MovingHead:
    case DeviceMesh::MovingLens: build_moving_light(b, id); break;
    case DeviceMesh::ParBase:
    case DeviceMesh::ParHead:
    case DeviceMesh::ParLens: build_par(b, id); break;
    case DeviceMesh::BarBase:
    case DeviceMesh::BarHead:
    case DeviceMesh::BarLens: build_bar(b, id); break;
    case DeviceMesh::StrobeBase:
    case DeviceMesh::StrobeHead:
    case DeviceMesh::StrobeLens: build_strobe(b, id); break;
    case DeviceMesh::Projector: build_projector(b); break;
    case DeviceMesh::Laser: build_laser(b); break;
    case DeviceMesh::FireworkRack: build_firework_rack(b); break;
    case DeviceMesh::DronePad: build_drone_pad(b); break;
    case DeviceMesh::Nozzle: build_nozzle(b); break;
    case DeviceMesh::Count: break;
    }
}

bool is_stage_family(std::string_view family) noexcept {
    return family == "moving_head" || family == "par" || family == "bar" || family == "strobe" ||
           family == "beam" || family == "spot";
}

StageParts stage_parts(std::string_view family) noexcept {
    if (family == "par") {
        return {DeviceMesh::ParBase, DeviceMesh::Count, DeviceMesh::ParHead, DeviceMesh::ParLens, 0.20f, 0.11f};
    }
    if (family == "bar") {
        return {DeviceMesh::BarBase, DeviceMesh::Count, DeviceMesh::BarHead, DeviceMesh::BarLens, 0.09f, 0.06f};
    }
    if (family == "strobe") {
        return {DeviceMesh::StrobeBase, DeviceMesh::Count, DeviceMesh::StrobeHead, DeviceMesh::StrobeLens, 0.18f, 0.07f};
    }
    return {DeviceMesh::MovingBase, DeviceMesh::MovingYoke, DeviceMesh::MovingHead, DeviceMesh::MovingLens, 0.42f, 0.19f};
}

StagePose stage_fixture_pose(const FixtureRuntime& fixture) {
    const StageParts parts = stage_parts(fixture.family);
    StagePose pose;
    pose.root = glm::translate(glm::mat4(1.0f), fixture.effective_anchor() + glm::vec3(0.0f, fixture.lift, 0.0f)) *
                fixture.effective_mount();
    pose.yoke = glm::rotate(pose.root, joint_angle(fixture, "motor_x"), glm::vec3(0.0f, 1.0f, 0.0f));
    pose.head = glm::translate(pose.yoke, glm::vec3(0.0f, parts.pivot_height, 0.0f));
    pose.head = glm::rotate(pose.head, joint_angle(fixture, "motor_y"), glm::vec3(1.0f, 0.0f, 0.0f));
    pose.lens_position = glm::vec3(pose.head * glm::vec4(0.0f, parts.lens_offset, 0.0f, 1.0f));
    pose.direction = glm::normalize(glm::mat3(pose.head) * glm::vec3(0.0f, 1.0f, 0.0f));
    return pose;
}

} // namespace e3d::dx12
