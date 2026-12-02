# Builtin Phases · Timers · 루프 통합 · 도메인 모델링 (`Flecs v4.2.0`)

## 1. 내장 9 Phases (토폴로지 실행 순)
1. `flecs::OnStart` — 첫 `progress()` 프레임에서 1회 실행 (**항상 메인 스레드 실행 보장**)
2. `flecs::OnLoad` — 입력·외부 데이터 적재
3. `flecs::PostLoad` — 원시 입력 → 고수준 액션 매핑
4. `flecs::PreUpdate` — 프레임 준비, 이전 프레임 임시 상태 정리
5. `flecs::OnUpdate` — 기본 Phase (핵심 게임/앱 시뮬레이션 로직)
6. `flecs::OnValidate` — 충돌 감지 등 상태 불변성 검증
7. `flecs::PostUpdate` — 검증 결과 보정 (위치 해결 등)
8. `flecs::PreStore` — 행렬 계산, 렌더 스냅샷 보간 등 렌더 준비
9. `flecs::OnStore` — 최종 렌더링/출력 제출

- 같은 Phase 내에서는 **선언(엔티티 ID) 순서**로 실행된다. 미매칭(엔티티 0개) 시스템은 자동으로 휴면 처리된다.

## 2. Tasks · Timers · Tick Sources · `system_ctx`
- **Tasks**: 쿼리 term이 없거나(`world.system("Heartbeat").run(...)`) 고정 소스/`Singleton`만 쿼리하는 시스템 → 매 프레임 1회 실행.
- **Timers & Tick Sources (`FLECS_TIMER`)**:
  - `.interval(0.2f)`: 초 단위 주기 실행. 콜백 내부 경과 시간은 `it.delta_time()` 대신 **`it.delta_system_time()`** 사용 필수!
  - `.rate(N)`: N틱마다 실행. `.timeout(sec)`: 1회성 지연 실행.
  - **공유 & 중첩(Nested) Tick Source**: `auto each_sec = world.timer().interval(1.0f);` → 여러 시스템에 `.set_tick_source(each_sec)`. `rate`에 입력 tick source를 연결해 중첩 가능: `auto each_min = world.timer().rate(60, each_sec);`. `stop()` / `start()`, `ecs_randomize_timers()`로 초기 위상 분산.
- **Async Tasks 스레딩 (`world.set_task_threads(N)`)**: 내부 워커 풀(`set_threads`) 대신 외부 엔진 잡 시스템을 쓰려면 `ecs_os_api_t::task_new_` / `task_join_` 콜백을 등록하고 `world.set_task_threads(4)`를 호출한다(프레임마다 온디맨드 태스크 생성·조인).
- **System Context**: `.ctx(&aux_query)` → 콜백에서 `auto* q = it.ctx<AuxQuery>();`.

## 3. 실행 루프 통합 패턴
1. **App Addon (`FLECS_APP`)**: `world.app().enable_stats().enable_rest().target_fps(60).run();`
2. **표준 루프**: `world.set_target_fps(60); while (!world.should_quit()) { world.progress(dt); }` (`dt == 0`이면 경과 시간 자동 측정, 첫 프레임 16ms 추정).
3. **수동 다중 파이프라인**: `world.frame_begin(dt)` → `world.run_pipeline(fixed_pip, fixed_dt)` → `world.run_pipeline(render_pip, dt)` → `world.frame_end()`. (Frame 종료 후 1회 실행은 `world.run_post_frame(fn, ctx)`).

## 4. 실전 도메인 모델링 패턴 (`examples/game_mechanics/`)
- **Inventory (`inventory_system`)**: `ContainedBy`를 `flecs::Exclusive`로 지정(`item.add<ContainedBy>(bag)`). 스택형은 `Amount`, 개별 내구도는 `set_auto_override<Health>`, 순회 중 이동/파괴는 `stage` + `stage.merge()`.
- **Scene Management (`scene_management`)**: `ActiveScene`을 `Exclusive` 싱글턴 관계로 두고 `OnAdd` 옵저버에서 `ecs.delete_with(flecs::ChildOf, ecs.entity<SceneRoot>())` 정리. 씬별 파이프라인(`without<OtherScene>()`)으로 `set_pipeline()` 전환.
- **Factory (`factory`)**: 상태는 `enum class FactoryState` 관계, 입출력 슬롯은 `(Stores, recipe)` 관계 컴포넌트, 고정 대상 접근은 `on_set` 훅에서 `flecs::ref<Stores>` 캐싱.
