# 표준 Flecs-Core 모듈 & 파이프라인 스캐폴드 예제 (`Flecs v4.2.0`)

```cpp
#include <flecs.h>

namespace app::core {

struct Position { double x = 0, y = 0, z = 0; };
struct Velocity { double x = 0, y = 0, z = 0; };
struct NetDirty { static constexpr bool dont_fragment = true; };

enum class ActorState { Idle, Moving, Stunned };

struct PhysicsHandle {
    uint32_t body_id = 0;
};

struct CoreModule {
    flecs::entity sim_pre;
    flecs::entity sim_step;
    flecs::entity sim_post;
    flecs::entity fixed_pipeline;

    explicit CoreModule(flecs::world& world) {
        world.module<CoreModule>();

        // 1. Register components & traits before use
        world.component<Position>();
        world.component<Velocity>();
        world.component<NetDirty>();
        world.component<ActorState>(); // auto Exclusive

        world.component<PhysicsHandle>()
            .on_remove([](flecs::entity e, PhysicsHandle& h) {
                // Release native handle safely in hook
                h.body_id = 0;
            });

        // 2. Phases & Pipeline
        sim_pre  = world.entity("SimPre").add(flecs::Phase);
        sim_step = world.entity("SimStep").add(flecs::Phase).depends_on(sim_pre);
        sim_post = world.entity("SimPost").add(flecs::Phase).depends_on(sim_step);

        fixed_pipeline = world.pipeline("FixedPipeline")
            .with(flecs::System)
            .with(flecs::Phase).cascade(flecs::DependsOn)
            .without(flecs::Disabled).up(flecs::DependsOn)
            .without(flecs::Disabled).up(flecs::ChildOf)
            .build();

        // 3. Systems
        world.system<Position, const Velocity>("IntegrateMove")
            .kind(sim_step)
            .with(ActorState::Moving)
            .multi_threaded()
            .write<NetDirty>() // Required when calling stage add<NetDirty>() in MT!
            .each([](flecs::iter& it, size_t i, Position& p, const Velocity& v) {
                p.x += v.x * it.delta_time();
                p.y += v.y * it.delta_time();
                p.z += v.z * it.delta_time();
                it.entity(i).add<NetDirty>();
            });
    }
};

} // namespace app::core

// Usage in main loop:
// flecs::world world;
// world.set_threads(4);
// auto core = world.import<app::core::CoreModule>();
// flecs::entity fixed_pip = core.get<app::core::CoreModule>().fixed_pipeline;
//
// // Option A (multiple pipelines per frame): wrap run_pipeline in frame_begin/frame_end!
// world.frame_begin(dt);
// world.run_pipeline(fixed_pip, dt);
// world.frame_end();
//
// // Option B (single active pipeline): set_pipeline + progress()
// // world.set_pipeline(fixed_pip);
// // world.progress(dt);
```
