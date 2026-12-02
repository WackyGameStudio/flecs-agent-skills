# 모듈 · 다중 파이프라인 · 계층 · 프리팹 슬롯 패턴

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

// System registration (use kind(0) + add<FixedSimTag>() if not using DependsOn on pipeline tag):
world.system<Position, const Velocity>("Integrate")
    .kind(ph_step)
    .add<FixedSimTag>()
    .each([](flecs::iter& it, size_t, Position& p, const Velocity& v) { ... });

// Main loop:
world.frame_begin(frame_dt);
while (accum >= fixed_dt) {
    world.run_pipeline(fixed_pip, fixed_dt);
    accum -= fixed_dt;
}
world.run_pipeline(render_pip, frame_dt);
world.frame_end();
```

## 3. `ChildOf` vs `Parent` 계층 선택 및 혼합 쿼리
- **비단편화 `Parent` 계층**: `auto child = world.entity(flecs::Parent{parent}, "Child");`
  - 장점: 부모 수천 개여도 테이블 단편화 0, `OrderedChildren` 순서 유지, 프리팹 자식이 컴포넌트 상속 + `TreeSpawner` 캐싱(10배+ 고속).
  - 단점: 개별 자식 삭제 $O(n)$, `Or`/`Not` 미지원, `up`/`cascade` 느림.
- **혼합 환경에서 `cascade` 최적화**:
  - `q_childof`: `.term_at(1).cascade().without<flecs::Parent>()`
  - `q_parent`: `Position, Parent` + `.group_by(flecs::ParentDepth)`
  - `depth = 0..max_depth-1` 루프에서 양쪽 `.set_group(depth)`로 깊이 동기화 순회.

## 4. 프리팹 O(1) 슬롯 (`Parent` 기반)
```cpp
auto ship = world.prefab("SpaceShip");
auto engine_slot = world.prefab(flecs::Parent{ship}, "Engine").set<Thrust>({100});
auto inst = world.entity("my_ship").is_a(ship);
flecs::entity inst_engine = inst.target(engine_slot); // O(1) 슬롯 조회!
```

## 5. ID 격리 (`Entity Ranges`)
멀티월드/네트워크 환경에서는 `auto range = world.range_new(min, max);`와 `ecs_new_from_range(world, range)`로 로컬 ID와 복제 ID 재활용 풀을 완전히 분리한다.
