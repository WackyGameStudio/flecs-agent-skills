# 빌드 플래그 · Remote API · Shell · 관측성 레퍼런스 (`Flecs v4.2.0`)

## 1. 주요 `FLECS_*` 빌드 플래그
- **커스텀 빌드**: `-DFLECS_CUSTOM_BUILD` 후 필요한 모듈만 `-DFLECS_SYSTEM -DFLECS_PIPELINE ...` 활성화 (또는 `-DFLECS_NO_*`로 제외).
- **멀티월드 & 성능/안전 플래그**:
  - `FLECS_MULTI_WORLD`: 복수 `flecs::world` 간 C++ 컴포넌트 ID 공유 (서버+클라이언트 동시 구동 시 필수).
  - `FLECS_CPP_NO_AUTO_REGISTRATION`: 미등록 컴포넌트 사용 시 패닉(C++ 조회 오버헤드 축소).
  - `FLECS_CREATE_MEMBER_ENTITIES`: 메타 멤버를 엔티티로 생성.
  - `FLECS_SCRIPT_MATH`: `.flecs` 스크립트 수학 함수/난수(`flecs.script.math`) 활성화.
  - `FLECS_SANITIZE`: 할당자/스토리지 검증 강화 (`flecs_no_addons`에는 미포함).
  - `FLECS_EXCLUSIVE_ACCESS`: 동시 접근 감시.

## 2. REST API & Explorer (`FLECS_REST`)
```cpp
world.import<flecs::stats>();
world.set<flecs::Rest>({}); // 기본 포트 27750; 프로덕션/보안 필요 시 {.readonly = true}
```
- 주요 엔드포인트:
  - `GET/PUT/DELETE /entity/<path>`, `GET/PUT/DELETE /component/<path>?component=C`
  - `PUT /toggle/<path>?enable=true|false[&component=C]`
  - `GET /query?expr=<FQL>&values=true&query_plan=true&query_profile=true`
  - `GET /world`, `/components`, `/queries`, `/tables`, `/type_info/<path>`
  - `GET /stats/world?period=1s|1m|1h|1d|1w`, `GET /stats/pipeline`
  - `GET /commands/capture`, `GET /commands/frame/<frame>` (지연 커맨드 프레임 캡처)
  - `PUT /action/shrink_memory`, `GET /call/<fn>?arg=val`, `PUT /script/<path>`
  - `PUT /shell/session`, `PUT /shell/session/<id>`
- **공통 쿼리 파라미터 & JS 클라이언트**: `values=true`, `table_info=true`, `try=true` 등 지원. 웹 클라이언트는 `<script src="flecs.js">` ([flecs.js](https://www.flecs.dev/explorer/flecs.js))로 `let conn = flecs.connect("localhost");` 연결 가능.

## 3. Stats, Metrics & Alerts (`v4.2.0` 검증 코드)
```cpp
// 중요: C++ alerts/metrics 래퍼 사용 전 반드시 해당 모듈을 import해야 한다 (누락 시 크래시!).
world.import<flecs::stats>();
world.import<flecs::metrics>();
world.import<flecs::alerts>();

world.component<Health>().member<float>("v");

world.alert<const Health>("LowHealth")
    .message("Entity $this has low health")
    .severity<flecs::alerts::Warning>()
    .severity_filter<flecs::alerts::Error>(world.id<InCombat>())
    .build();

world.metric("HealthGauge")
    .member<Health>("v")
    .kind<flecs::metrics::Gauge>();
```
- **Stats**: `ecs_measure_system_time(world, true)` 활성화 후 `ecs_system_stats_get` / `ecs_pipeline_stats_get` / `ecs_memory_get`.
- **Alerts 심각도 C vs C++ 차이**: C API에는 `EcsAlertInfo`, `EcsAlertWarning`, `EcsAlertError`, `EcsAlertCritical` 4단계가 있으나, C++ `flecs::alerts` 래퍼에는 `Info`, `Warning`, `Error` 3종만 정의되어 있다.
- **Metrics 종류**: `flecs::metrics::{Gauge, Counter, CounterIncrement, CounterId}`.

## 4. Flecs Shell (`FLECS_SCRIPT_SHELL`)
- 임포트 및 세션 실행:
  - `ECS_IMPORT(world, FlecsScriptShell);`
  - `ecs_entity_t s = ecs_shell_session_init(world, &(ecs_shell_session_desc_t){0});`
  - `ecs_shell_result_t r = ecs_shell_run(world, s, "cd game; ls");` → 확인 후 `ecs_shell_result_fini(world, &r);`
- 주요 내장 명령: `help`, `man`, `schema`, `cd`, `pwd`, `ls`, `tree`, `cat`, `get`, `set`, `add`, `rm`, `new`, `mv`, `find`, `grep`, `query`, `eval`, `scripts`, `script_read/write/replace/patch/errors/diff/save/reload/undo`.
- **커스텀 명령 등록 (`command_paths`)**:
  ```c
  ecs_entity_t cmds = ecs_entity(world, { .name = "game.commands" });
  ecs_entity_t cmd = ecs_function(world, { .name = "spawn", .parent = cmds, .callback = spawn_cb, ... });
  ecs_doc_set_brief(world, cmd, "Spawn prefab");
  EcsScriptShell *sh = ecs_singleton_ensure(world, EcsScriptShell);
  ecs_vec_append_t(NULL, &sh->command_paths, ecs_entity_t)[0] = cmds;
  ecs_singleton_modified(world, EcsScriptShell);
  ```
- **Shell Resources (파일/이미지 결과 반환)**: 명령 반환 타입을 `ecs_id(ecs_shell_resource_t)`로 두고 콜백에서 `ecs_shell_resource_create(ctx->world, ecs_shell_get_session(ctx->world), "image/png", bytes, len, result->ptr)` 호출.
