// Unified C++20 / .flecs verification suite for flecs-agent-skills v0.2.0 (Flecs v4.2.0 tag).
#include <flecs.h>
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <string>
#include <vector>

#define CHECK(cond) \
    do { \
        if (!(cond)) { \
            std::printf("CHECK FAILED [%s]: %s (line %d)\n", test_name, #cond, __LINE__); \
            return 1; \
        } \
    } while (0)

// ---------------------------------------------------------------------------
// 1. core_module_template
// ---------------------------------------------------------------------------
namespace test_core {
struct Position { double x = 0, y = 0, z = 0; };
struct Velocity { double x = 0, y = 0, z = 0; };
struct NetDirty { static constexpr bool dont_fragment = true; };
enum class ActorState { Idle, Moving, Stunned };
struct PhysicsHandle { uint32_t body_id = 0; };

struct CoreModule {
    flecs::entity sim_pre, sim_step, sim_post, fixed_pipeline;

    explicit CoreModule(flecs::world& world) {
        world.module<CoreModule>();
        world.component<Position>();
        world.component<Velocity>();
        world.component<NetDirty>();
        world.component<ActorState>();
        world.component<PhysicsHandle>()
            .on_remove([](flecs::entity, PhysicsHandle& h) { h.body_id = 0; });

        sim_pre  = world.entity("SimPre").add(flecs::Phase);
        sim_step = world.entity("SimStep").add(flecs::Phase).depends_on(sim_pre);
        sim_post = world.entity("SimPost").add(flecs::Phase).depends_on(sim_step);

        fixed_pipeline = world.pipeline("FixedPipeline")
            .with(flecs::System)
            .with(flecs::Phase).cascade(flecs::DependsOn)
            .without(flecs::Disabled).up(flecs::DependsOn)
            .without(flecs::Disabled).up(flecs::ChildOf)
            .build();

        world.system<Position, const Velocity>("IntegrateMove")
            .kind(sim_step)
            .with(ActorState::Moving)
            .multi_threaded()
            .write<NetDirty>()
            .each([](flecs::iter& it, size_t i, Position& p, const Velocity& v) {
                p.x += v.x * it.delta_time();
                p.y += v.y * it.delta_time();
                p.z += v.z * it.delta_time();
                it.entity(i).add<NetDirty>();
            });
    }
};
} // namespace test_core

static int test_core_module_template() {
    const char* test_name = "core_module_template";
    using namespace test_core;
    flecs::world world;
    world.set_threads(4);
    auto m = world.import<CoreModule>();
    CHECK(m.has<CoreModule>());

    flecs::entity pip = world.lookup("test_core::CoreModule::FixedPipeline");
    CHECK(pip.is_valid());

    for (int i = 0; i < 100; ++i) {
        world.entity()
            .set<Position>({})
            .set<Velocity>({2.0, 0.0, 0.0})
            .add(ActorState::Moving);
    }

    // frame_begin / frame_end ensures worker threads receive world.delta_time()
    world.frame_begin(0.5f);
    world.run_pipeline(pip, 0.5f);
    world.frame_end();

    int ok = 0;
    world.each([&](flecs::entity e, const Position& p) {
        if (e.has<NetDirty>() && p.x == 1.0) {
            ++ok;
        }
    });
    CHECK(ok == 100);
    return 0;
}

// ---------------------------------------------------------------------------
// 2. pipeline_patterns
// ---------------------------------------------------------------------------
namespace test_pip {
struct Pos { float x = 0; };
struct Vel { float x = 1; };
struct FixedSimTag {};
struct StepOrder {};
} // namespace test_pip

static int test_pipeline_patterns() {
    const char* test_name = "pipeline_patterns";
    using namespace test_pip;
    flecs::world world;

    auto ph_step = world.entity("SimStep").add(flecs::Phase);
    auto fixed_pip = world.pipeline("FixedSimPipeline")
        .with(flecs::System)
        .with(flecs::Phase).cascade(flecs::DependsOn)
        .without(flecs::Disabled).up(flecs::DependsOn)
        .without(flecs::Disabled).up(flecs::ChildOf)
        .with<FixedSimTag>()
        .build();

    // .add<FixedSimTag>() goes on the built flecs::system entity after .each()/.run()
    world.system<Pos, const Vel>("Integrate")
        .kind(ph_step)
        .each([](flecs::iter& it, size_t, Pos& p, const Vel& v) {
            p.x += v.x * it.delta_time();
        })
        .add<FixedSimTag>();

    world.system<Pos>("IgnoredByFixed")
        .kind(ph_step)
        .each([](Pos& p) { p.x += 1000.0f; });

    auto e = world.entity().set<Pos>({}).set<Vel>({4.0f});
    world.frame_begin(0.25f);
    world.run_pipeline(fixed_pip, 0.25f);
    world.frame_end();
    CHECK(e.get<Pos>().x == 1.0f);

    // OrderedChildren parent maintains exact child iteration order
    auto parent = world.entity("OrderedParent").add(flecs::OrderedChildren);
    auto c1 = world.entity("C1").child_of(parent).add<StepOrder>();
    auto c2 = world.entity("C2").child_of(parent).add<StepOrder>();
    auto c3 = world.entity("C3").child_of(parent).add<StepOrder>();
    std::vector<flecs::entity_t> seen;
    parent.children([&](flecs::entity ch) { seen.push_back(ch.id()); });
    CHECK(seen.size() == 3);
    CHECK(seen[0] == c1.id() && seen[1] == c2.id() && seen[2] == c3.id());
    return 0;
}

// ---------------------------------------------------------------------------
// 3. prefab_slot
// ---------------------------------------------------------------------------
namespace test_prefab {
struct Health { float value = 100.0f; };
struct TurretHead {};
struct Defense { float armor = 10.0f; };
struct Turret {};
struct TurretModule {
    flecs::entity head_prefab;
    explicit TurretModule(flecs::world& world) {
        world.module<TurretModule>();
        world.component<Defense>().add(flecs::OnInstantiate, flecs::Inherit);
        auto base = world.prefab<Turret>()
            .set_auto_override<Health>({100.0f})
            .set<Defense>({20.0f});
        head_prefab = world.prefab(flecs::Parent{base}, "TurretHead");
    }
};
} // namespace test_prefab

static int test_prefab_slot() {
    const char* test_name = "prefab_slot";
    using namespace test_prefab;
    flecs::world world;
    auto turret_mod = world.import<TurretModule>();
    const TurretModule* t = turret_mod.try_get<TurretModule>();
    CHECK(t != nullptr);

    auto heavy = world.prefab("HeavyTurret")
        .is_a<Turret>()
        .set<Defense>({50.0f});

    auto inst = world.entity("MyTurret").is_a(heavy);
    CHECK(inst.has<Health>());
    CHECK(inst.owns<Health>());         // auto_override -> owned copy
    CHECK(!inst.owns<Defense>());       // shared from HeavyTurret
    CHECK(inst.get<Defense>().armor == 50.0f);

    auto head = inst.target(t->head_prefab);
    CHECK(head.is_valid());
    CHECK(head.parent() == inst);
    return 0;
}

// ---------------------------------------------------------------------------
// 4. entity_ops
// ---------------------------------------------------------------------------
namespace test_ops {
struct Inventory { int coins = 0; };
struct Shield { float hp = 0; };
struct GameClock { float elapsed = 0; };
} // namespace test_ops

static int test_entity_ops() {
    const char* test_name = "entity_ops";
    using namespace test_ops;
    flecs::world world;

    // Singleton
    world.component<GameClock>().add(flecs::Singleton);
    world.set<GameClock>({12.5f});
    CHECK(world.get<GameClock>().elapsed == 12.5f);

    // insert / ensure / try_get / ref
    auto hero = world.entity("Hero");
    hero.insert([](Inventory& inv, Shield& sh) {
        inv.coins = 42;
        sh.hp = 80.0f;
    });
    flecs::ref<Inventory> inv_ref = hero.get_ref<Inventory>();
    CHECK(inv_ref->coins == 42);

    // CanToggle component
    world.component<Shield>().add(flecs::CanToggle);
    hero.disable<Shield>();
    CHECK(!hero.enabled<Shield>());
    hero.enable<Shield>();
    CHECK(hero.enabled<Shield>());

    // clear keeps entity ID alive while removing all components
    flecs::entity_t raw_id = hero.id();
    hero.clear();
    CHECK(hero.is_alive());
    CHECK(!hero.has<Inventory>());
    CHECK(hero.id() == raw_id);

    // destruct + normal recycling bumps generation; set_version + make_alive restores explicit versioned ID
    hero.destruct();
    CHECK(!hero.is_alive());
    auto recycled = world.entity();
    CHECK(recycled.is_alive());
    CHECK(recycled.id() != raw_id);

    const flecs::entity_t net_id = (1ULL << 32) | 10000ULL;
    world.set_version(net_id);
    auto restored = world.make_alive(net_id);
    CHECK(restored.is_alive());
    CHECK(restored.id() == net_id);
    return 0;
}

// ---------------------------------------------------------------------------
// 5. sync_points_and_observers
// ---------------------------------------------------------------------------
namespace test_sync {
struct Position { float x = 0; };
struct Health { float v = 100; };
struct Active {};
struct OnHitEvent { float dmg = 0; };
struct StoredTarget { flecs::entity target; };
} // namespace test_sync

static int test_sync_points_and_observers() {
    const char* test_name = "sync_points_and_observers";
    using namespace test_sync;
    flecs::world world;

    // detect_changes: separate writer (run + it.skip) & reader (const T + detect_changes)
    auto reader_q = world.query_builder<const Position>().detect_changes().build();

    auto e1 = world.entity().set<Position>({1.0f});
    auto e2 = world.entity().set<Position>({2.0f});

    // Initial check marks terms synced after iteration
    CHECK(reader_q.changed() == true);
    int initial_count = 0;
    reader_q.each([&](flecs::iter& it, size_t, const Position&) {
        if (it.changed()) ++initial_count;
    });
    CHECK(initial_count == 2);
    CHECK(reader_q.changed() == false);

    // Writer checks whether update is needed; calls it.skip() when clean so reader stays clean
    bool do_write = false;
    auto writer_sys = world.system<Position>("ConditionalWriter")
        .kind(0)
        .run([&](flecs::iter& it) {
            while (it.next()) {
                if (!do_write) {
                    it.skip();
                    continue;
                }
                auto pos = it.field<Position>(0);
                for (auto i : it) {
                    pos[i].x += 5.0f;
                }
            }
        });

    writer_sys.run();
    CHECK(reader_q.changed() == false);

    do_write = true;
    writer_sys.run();
    CHECK(reader_q.changed() == true);
    int updated_count = 0;
    reader_q.each([&](flecs::iter& it, size_t, const Position&) {
        if (it.changed()) ++updated_count;
    });
    CHECK(updated_count == 2);

    // Monitor observer + custom entity event
    int monitor_enters = 0;
    int monitor_exits = 0;
    world.observer<const Position, const Active>("MonitorActivePos")
        .event(flecs::Monitor)
        .each([&](flecs::iter& it, size_t, const Position&, const Active&) {
            if (it.event() == flecs::OnAdd) ++monitor_enters;
            else if (it.event() == flecs::OnRemove) ++monitor_exits;
        });

    e1.add<Active>();
    CHECK(monitor_enters == 1);
    e1.remove<Active>();
    CHECK(monitor_exits == 1);

    float total_dmg = 0.0f;
    e2.observe<OnHitEvent>([&](OnHitEvent& ev) { total_dmg += ev.dmg; });
    e2.emit<OnHitEvent>({15.5f});
    CHECK(total_dmg == 15.5f);

    // Stored entity handle inside deferred/system context uses .stage(it)
    auto holder = world.entity().set<StoredTarget>({e2});
    auto cleaner = world.system<StoredTarget>("Cleaner")
        .kind(0)
        .each([](flecs::iter& it, size_t, StoredTarget& st) {
            if (st.target.is_alive()) {
                st.target.stage(it).add<Active>();
            }
        });
    (void)holder;
    cleaner.run();
    CHECK(e2.has<Active>());
    return 0;
}

// ---------------------------------------------------------------------------
// 6. meta_and_json
// ---------------------------------------------------------------------------
namespace test_meta {
struct Vec2 { float x = 0, y = 0; };
struct Stats {
    Vec2 velocity;
    float speed = 0;
};
enum class Mode { Walking, Sprinting };
} // namespace test_meta

static int test_meta_and_json() {
    const char* test_name = "meta_and_json";
    using namespace test_meta;
    flecs::world world;
    world.import<flecs::units>();

    // Register leaf/nested types before parent structs
    world.component<Mode>()
        .constant("Walking", Mode::Walking)
        .constant("Sprinting", Mode::Sprinting);

    world.component<Vec2>()
        .member<float>("x")
        .member<float>("y");

    world.component<Stats>()
        .member<Vec2>("velocity")
        .member<float, flecs::units::speed::MetersPerSecond>("speed")
        .range(0.0, 100.0);

    auto e = world.entity("Runner").set<Stats>({{3.0f, 4.0f}, 5.0f});
    flecs::string json = e.to_json();
    CHECK(json.c_str() != nullptr);
    CHECK(std::strstr(json.c_str(), "velocity") != nullptr);

    auto e2 = world.entity("Loaded");
    const char* input_json = R"({"components":{"test_meta.Stats":{"velocity":{"x":6,"y":8},"speed":10}}})";
    e2.from_json(input_json);
    CHECK(e2.has<Stats>());
    CHECK(e2.get<Stats>().velocity.x == 6.0f);
    CHECK(e2.get<Stats>().speed == 10.0f);
    return 0;
}

// ---------------------------------------------------------------------------
// 7. alerts_metrics_rest
// ---------------------------------------------------------------------------
namespace test_obs {
struct Health { float v = 100.0f; };
struct InCombat {};
} // namespace test_obs

static int test_alerts_metrics_rest() {
    const char* test_name = "alerts_metrics_rest";
    using namespace test_obs;
    flecs::world world;
    world.import<flecs::stats>();
    world.import<flecs::metrics>();
    world.import<flecs::alerts>();

    world.component<Health>().member<float>("v");

    auto a = world.alert<const Health>("LowHealth")
        .message("Health is below threshold")
        .severity<flecs::alerts::Warning>()
        .severity_filter<flecs::alerts::Error>(world.id<InCombat>())
        .build();
    CHECK(a.is_valid());

    flecs::entity m = world.metric("HealthGauge")
        .member<Health>("v")
        .kind<flecs::metrics::Gauge>();
    CHECK(m.is_valid());

    flecs::Rest rest_cfg{};
    rest_cfg.readonly = true;
    world.set<flecs::Rest>(rest_cfg);

    auto hero = world.entity("Hero").set<Health>({10.0f}).add<InCombat>();
    world.progress();
    CHECK(hero.is_alive());
    return 0;
}

// ---------------------------------------------------------------------------
// 8. fql_cheatsheet
// ---------------------------------------------------------------------------
namespace test_fql {
struct Position { float x = 0, y = 0; };
struct Velocity { float x = 0; };
struct Dead {};
struct Team { int id = 0; };
struct Likes {};
} // namespace test_fql

static int test_fql_cheatsheet() {
    const char* test_name = "fql_cheatsheet";
    using namespace test_fql;
    flecs::world world;
    world.component<Position>();
    world.component<Velocity>();
    world.component<Dead>();
    world.component<Team>();
    world.component<Likes>();

    auto alice = world.entity("Alice").set<Position>({1.0f, 0.0f}).set<Team>({2});
    auto bob   = world.entity("Bob").set<Position>({3.0f, 0.0f}).set<Team>({1}).add<Likes>(alice);
    auto ghost = world.entity("Ghost").set<Position>({9.0f, 0.0f}).add<Dead>();
    (void)bob;
    (void)ghost;

    auto q_fql = world.query_builder<>()
        .expr("test_fql.Position, !test_fql.Dead, ?test_fql.Velocity")
        .build();
    int alive = 0;
    q_fql.each([&](flecs::entity) { ++alive; });
    CHECK(alive == 2);

    auto q_order = world.query_builder<const Position>()
        .order_by<Position>([](flecs::entity_t, const Position* a, flecs::entity_t, const Position* b) {
            return (a->x > b->x) - (a->x < b->x);
        })
        .build();
    std::vector<float> xs;
    q_order.each([&](const Position& p) { xs.push_back(p.x); });
    CHECK(xs.size() == 3 && xs[0] == 1.0f && xs[1] == 3.0f && xs[2] == 9.0f);

    auto q_find = world.query<const Position, const Team>();
    auto found = q_find.find([](const Position&, const Team& t) { return t.id == 2; });
    CHECK(found == alice);
    return 0;
}

// ---------------------------------------------------------------------------
// 9. script_v420
// ---------------------------------------------------------------------------
namespace test_script {
struct Height { float value = 1.0f; };
struct BrickTag {};
struct SlateTag {};
struct Selected {};
} // namespace test_script

static int test_script_v420() {
    const char* test_name = "script_v420";
    using namespace test_script;
    flecs::world world;
    ECS_IMPORT(world.c_ptr(), FlecsScriptInput);

    world.component<Height>().member<float>("value");
    world.component<BrickTag>();
    world.component<SlateTag>();
    world.component<Selected>();

    const char* script_src = R"(
module game.scene
using flecs.script
using test_script

struct Facade(height: f32)
template BrickFacade : Facade { box { Height: {height}; BrickTag } }
template SlateFacade : Facade { box { Height: {height}; SlateTag } }

template Wall {
    prop facade: template Facade = BrickFacade
    prop count: i32 = 3
    mut active = false

    for i in 0..count {
        "seg_{i}" {
            facade: {height: i + 1}
        }
    }

    async {
        while true {
            await on.activate(this)
            active = !active
        }
    }
}

@tree Parent
prefab BaseWall {
    Height: {2.5}
}

Wall main_wall(facade: SlateFacade, count: 2)
)";

    flecs::entity s = world.script("v420_test").code(script_src).run();
    CHECK(s.is_valid());

    auto seg1 = world.lookup("game::scene::main_wall::seg_1::box");
    CHECK(seg1.is_valid());
    CHECK(seg1.has<SlateTag>());
    CHECK(seg1.get<Height>().value == 2.0f);
    return 0;
}

// ---------------------------------------------------------------------------
// 10. relationships_and_timers
// ---------------------------------------------------------------------------
namespace test_rel {
struct Eats { float amount = 0.0f; };
struct Pos { float x = 0.0f, y = 0.0f; };
struct Begin {};
struct End {};
struct TagRel {};
struct Likes {};
} // namespace test_rel

static int test_relationships_and_timers() {
    const char* test_name = "relationships_and_timers";
    using namespace test_rel;
    flecs::world world;

    world.component<TagRel>().add(flecs::PairIsTag);

    auto apples = world.entity("Apples");
    auto e = world.entity("Actor");
    e.set_doc_name("Display Actor");
    CHECK(std::strcmp(e.doc_name(), "Display Actor") == 0);

    // 1st-type pair data (Eats), 2nd-type pair data (Begin/End + Pos), PairIsTag (TagRel + Pos = tag)
    e.set<Eats>(apples, {3.5f});
    e.set<Begin, Pos>({1.0f, 2.0f});
    e.set<End, Pos>({5.0f, 6.0f});
    e.add<TagRel, Pos>();
    e.add<Likes>(apples);

    CHECK(e.get<Eats>(apples).amount == 3.5f);
    CHECK((e.get<Begin, Pos>().x == 1.0f));
    CHECK((e.get<End, Pos>().y == 6.0f));
    CHECK((e.has<TagRel, Pos>()));
    CHECK(e.target<Likes>() == apples);

    int pair_count = 0;
    bool saw_likes_apples = false;
    e.each([&](flecs::id id) {
        if (id.is_pair()) {
            ++pair_count;
            if (id.first() == world.id<Likes>() && id.second() == apples) {
                saw_likes_apples = true;
            }
        }
    });
    CHECK(pair_count >= 5);
    CHECK(saw_likes_apples);

    // Nested tick source (Timer + RateFilter)
    auto each_sec = world.timer().interval(1.0f);
    auto every_2s = world.timer().rate(2, each_sec);
    int hits = 0;
    world.system("NestedTickSys")
        .tick_source(every_2s)
        .run([&](flecs::iter& it) {
            while (it.next()) {}
            ++hits;
        });

    world.progress(1.0f);
    CHECK(hits == 0);
    world.progress(1.0f);
    CHECK(hits == 1);
    return 0;
}

int main() {
    std::setvbuf(stdout, nullptr, _IONBF, 0);
    std::setvbuf(stderr, nullptr, _IONBF, 0);
    ecs_log_set_level(-1);

    struct Case {
        const char* name;
        int (*fn)();
    };
    const Case cases[] = {
        {"core_module_template", test_core_module_template},
        {"pipeline_patterns", test_pipeline_patterns},
        {"prefab_slot", test_prefab_slot},
        {"entity_ops", test_entity_ops},
        {"sync_points_and_observers", test_sync_points_and_observers},
        {"meta_and_json", test_meta_and_json},
        {"alerts_metrics_rest", test_alerts_metrics_rest},
        {"fql_cheatsheet", test_fql_cheatsheet},
        {"script_v420", test_script_v420},
        {"relationships_and_timers", test_relationships_and_timers},
    };

    for (const auto& c : cases) {
        std::printf("[%-26s] RUNNING...\n", c.name);
        int rc = c.fn();
        std::printf("[%-26s] %s\n", c.name, rc == 0 ? "PASS" : "FAIL");
        if (rc != 0) {
            return 1;
        }
    }
    std::printf("All %zu Flecs v4.2.0 snippet test groups PASSED.\n", sizeof(cases) / sizeof(cases[0]));
    return 0;
}
