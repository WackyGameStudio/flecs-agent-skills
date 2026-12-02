# 모듈 · 다중 파이프라인 · 계층 · 프리팹 슬롯 패턴 (`Flecs v4.2.0`)

## 1. Feature-Swapping 모듈 분리 패턴
- **데이터 모듈 (`components.*`)**: 컴포넌트/태그/관계/`flecs::meta`만 등록.
- **구현 모듈 (`systems.*`)**: `world.import<components::physics>()` 후 시스템·훅·옵저버 등록.
- 앱/게임 코드는 `components.*`만 알고 `systems.*` 내부 시스템을 직접 참조하지 않으므로 백엔드 교체가 자유롭다.

## 2. 커스텀 파이프라인 & 수동 프레임 루프
```cpp
// Custom phases without builtin dependency:
auto ph_pre  = world.entity("SimPre").add(flecs::Phase);
auto ph_step = world.entity("SimStep").add(flecs::Phase).depends_on(ph_pre);
auto ph_post = world.entity("SimPost").add(flecs::Phase).depends_on(ph_step);

// Custom pipeline matching systems tagged with FixedSimTag:
auto fixed_pip = world.pipeline("FixedSimPipeline")
    .with(flecs::System)
    .with(flecs::Phase).cascade(flecs::DependsOn)
    .without(flecs::Disabled).up(flecs::DependsOn)
    .without(flecs::Disabled).up(flecs::ChildOf)
    .with<FixedSimTag>()
    .build();

// IMPORTANT: system_builder에는 .add()가 없으므로 .each()/.run() 뒤 flecs::system에 .add<Tag>() 호출!
world.system<Position, const Velocity>("Integrate")
    .kind(ph_step)
    .each([](flecs::iter& it, size_t, Position& p, const Velocity& v) {
        p.x += v.x * it.delta_time();
        p.y += v.y * it.delta_time();
    })
    .add<FixedSimTag>();

// Main loop — multi_threaded() 시스템에서 it.delta_time()이 유효하려면 frame_begin/frame_end 필수!
world.frame_begin(frame_dt);
while (accum >= fixed_dt) {
    world.run_pipeline(fixed_pip, fixed_dt);
    accum -= fixed_dt;
}
world.run_pipeline(render_pip, frame_dt);
world.frame_end();
```
> [!WARNING]
> `world.frame_begin()`/`frame_end()` 없이 `world.run_pipeline(pip, dt)`만 단독 호출하면, `.multi_threaded()` 시스템의 워커 스레드에서 `it.delta_time()`이 `0`으로 전달된다. 단일 파이프라인 전환 시에는 `world.set_pipeline(pip); world.progress(dt);`를 사용해도 동일하게 안전하다.

## 3. `ChildOf` vs `Parent` 계층 선택 및 혼합 쿼리
- **비단편화 `Parent` 계층**: `auto child = world.entity(flecs::Parent{parent}, "Child");`
  - 장점: 부모 수천 개여도 테이블 단편화 0, `OrderedChildren` 순서 유지, 프리팹 자식이 컴포넌트 상속 + `TreeSpawner` 캐싱(10배+ 고속).
  - 단점: 개별 자식 삭제 $O(n)$, `Or`/`Not` 미지원, `up`/`cascade` 느림.
- **`OrderedChildren` & 순서 제어**: `ChildOf` 부모에 `flecs::OrderedChildren`을 붙이면 `children()` 순회 시 생성/지정 순서가 유지됨(`it.table == NULL`). 순서 변경은 `ecs_set_child_order` / `parent.set_child_order(...)` 사용.
- **혼합 환경에서 `cascade` 최적화**:
  - `q_childof`: `.term_at(1).cascade().without<flecs::Parent>()`
  - `q_parent`: `Position, Parent` + `.group_by(flecs::ParentDepth)`
  - `depth = 0..max_depth-1` 루프에서 양쪽 `.set_group(depth)`로 깊이 동기화 순회.

## 4. 프리팹 변형 · 자동 오버라이드 · O(1) 슬롯
- **Variants & Typed Prefabs**: `world.prefab("Freighter").is_a(ship).set<Health>({150});` / `struct Turret { struct Head {}; };` → `world.prefab<Turret>(); world.prefab<Turret::Head>();`.
- **`auto_override`**: `(OnInstantiate, Inherit)` 컴포넌트라도 특정 프리팹에서 `prefab.auto_override<T>()` / `.set_auto_override<T>(val)` 지정 시 인스턴스마다 강제로 개별 사본을 소유함.
- **O(1) 슬롯 (`Parent` 기반)**:
  ```cpp
  auto ship = world.prefab("SpaceShip");
  auto engine_slot = world.prefab(flecs::Parent{ship}, "Engine").set<Thrust>({100});
  auto inst = world.entity("my_ship").is_a(ship);
  flecs::entity inst_engine = inst.target(engine_slot); // O(1) 슬롯 조회!
  ```
- **참고 (`ChildOf` + `SlotOf` 대비)**: `ChildOf` 계층에서는 슬롯 프리팹에 `.add(flecs::SlotOf, ship)`을 붙여 슬롯을 지정하는 전통 패턴도 존재하나, `v4.2.0`에서는 `flecs::Parent{ship}` 기반 계층이 `SlotOf` 없이도 `inst.target(slot_prefab)`로 $O(1)$ 슬롯 조회와 비단편화를 동시에 제공한다.

## 5. ID 격리 (`Entity Ranges`)
멀티월드/네트워크 환경에서는 `auto range = world.range_new(min, max);`와 `ecs_new_from_range(world, range)`로 로컬 ID와 복제 ID 재활용 풀을 완전히 분리한다.
