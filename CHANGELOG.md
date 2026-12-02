# Changelog

## [0.2.1] - 2026-12-02

### 수정
- `flecs-core-architect/SKILL.md`: `get_mut<T>()` 미보유 시 assert 반환으로 오기 교정 (`try_get_mut<T>()`가 `nullptr` 반환).

### 추가 (13개 Flecs `v4.2.0` 공식 매뉴얼 전 항목 커버리지 보강)
- 신규 레퍼런스 `flecs-core-architect/references/relationships-and-hierarchies.md`: 관계 도입 6가지 설계 신호, Pair 데이터 타입 결정 4단계 규칙(1st/2nd/`PairIsTag`/다중 부착), Pair 조회·검사 API(`is_pair`, `first`, `second`, `target`, `each`, C `ecs_search_offset`), DFS/BFS/Namespacing/`set_doc_name`, 파편화/성능 규칙.
- `entity-and-component-ops.md`: 비-POD 복잡한 컴포넌트 허용 기준, `ChildOf` 고유 경로명 vs `set_doc_name`.
- `module-and-pipeline-patterns.md`: `ChildOf`+`SlotOf` 대비 `Parent` O(1) 슬롯 비교 보완.
- `phases-and-loops.md`: 중첩 Tick Source(`rate(N, tick_source)`) 및 `world.set_task_threads(N)` + `ecs_os_api_t::task_new_` 외부 잡 시스템 연동.
- `query-fql-cheatsheet.md`: Member Value Queries(`Movement.value`) 및 Dependent Variables.
- `flecs-script-grammar.md`: Fine-grained Reactivity 규칙(`prop` 변경 시 `async` 재시작 vs `mut` 변경 시 미재시작), `flecs.script.doc`, `flecs.script.platform`.
- `build-flags-and-remote-api.md`: REST 파라미터/`flecs.js`, Flecs Shell 커스텀 명령 등록(`command_paths`) 및 Shell Resources(`ecs_shell_resource_create`).
- `tests/snippet_check/snippets.cpp`: 10번째 테스트 그룹 `relationships_and_timers` 추가.

## [0.2.0] - 2026-12-02

### 기준 버전 정책
- **Flecs `v4.2.0` 릴리스 태그 엄격 준수**: 공식 웹사이트(`flecs.dev/flecs`)가 `master` 기반으로 앞서 나간 미출시 문법(`prop x: value(T)`, `next_frame()`, `delay()`, 스크립트 `event`/`emit`, 익명 `vector(...)`/`map(...)`/`array(...)` 타입 등)을 스킬셋에서 제거하고 `v4.2.0` 태그 소스·예제 기준으로 통일.

### 수정 (P0 컴파일·런타임·문법 오류 & P1 의미 오류)
- `flecs-core-architect`:
  - `module-and-pipeline-patterns.md`: `system_builder::add` 컴파일 에러(C2039)를 `.each(...).add<FixedSimTag>()`로 수정.
  - `run_pipeline()` 호출 시 `frame_begin(dt)` / `frame_end()`로 감싸야 `.multi_threaded()` 시스템 워커 스레드에서 `it.delta_time() == 0`이 되지 않음을 필수 규칙 및 템플릿에 반영.
  - `traits-matrix.md`: `Exclusive` 애드온을 `Core`로 정정하고 데이터 관계 페어 사용 제약 오류 수정; `OnDelete` 컴포넌트 기본값이 문서상 `Panic`이나 `v4.2.0` C++ 실제 동작은 `Remove`이므로 명시적 지정 권장사항 추가.
- `flecs-queries-systems`:
  - `sync-points-and-observers.md`: `detect_changes` 예제를 `run()` 기반 writer(`it.skip()`) + reader(`it.changed()`) 패턴으로 정정하고, `yield_existing` 동작 표(`OnRemove`는 옵저버 삭제 시 발동) 추가.
- `flecs-meta-script`:
  - `flecs-script-grammar.md`: `@tree Parent`를 블록 바깥 선언 앞으로 교정, `prop facade: template Facade = BrickFacade` 등 `v4.2.0` 검증 문법으로 전면 수정.
- `flecs-review-ops`:
  - `build-flags-and-remote-api.md`: `flecs::alerts::Warning` / `Error`, `world.metric("Name").member<...>().kind<flecs::metrics::Gauge>()` 시그니처 교정 및 사용 전 `world.import<flecs::alerts>()`/`metrics()` 필수 규칙 추가.

### 추가 (v0.2.0 기능 보강)
- 신규 레퍼런스 4종:
  - `flecs-core-architect/references/entity-and-component-ops.md` (9대 연산, `is_alive`/`is_valid`, 싱글턴, `get_n`/`insert`, `flecs::ref`)
  - `flecs-core-architect/references/phases-and-loops.md` (9대 Phase, Tasks, Timers/TickSource, `system_ctx`, Inventory/Scene/Factory 패턴)
  - `flecs-review-ops/references/c-api-cheatsheet.md` (C11↔C++20 교차표, 메모리 소유권, 전방 선언)
- 기존 레퍼런스 보강: `query_flags`/`LOCKED_STORAGE`/`group_by` vs `order_by` 트레이드오프, Observer 전파/포워딩/필터/실행순서, `ECS_STRUCT`/`ECS_ENUM`, Flecs Shell 참고.
- `audit_flecs_usage.py` 고도화: 중첩 템플릿 `<...>` 파서, `ecs_query()` uncached 오탐 제거, `mt-missing-write-enum`, `stored-handle-without-stage`, `run-pipeline-without-frame-begin`, `v3-iter-callback`/`v3-set-override`, `.flecs` 스크립트 감사 4종, `--json`/`--fail-on` CLI 플래그 추가.
- 검증 인프라: `tests/snippet_check/` (CMake + C++20/Flecs `v4.2.0` 컴파일·실행 테스트), `tests/test_audit_script.py`, `.github/workflows/ci.yml` 추가.

## [0.1.0] - 2026-11-29
- 초기 4종 스킬 번들(`flecs-core-architect`, `flecs-queries-systems`, `flecs-meta-script`, `flecs-review-ops`) 및 정적 감사 스크립트 공개.
